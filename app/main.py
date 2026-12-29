import time

from app.collectors.fixture import FixtureCollector
from app.collectors.nginx import NginxFixtureCollector
from app.collectors.filesystem import FilesystemFixtureCollector
from app.security.collector import SecurityFixtureCollector
from app.security.analyzer import analyze_security
from app.collectors.runner import collect_all
from app.core.correlation import correlate_sources
from app.core.topology import build_topology, save_topology
from app.core.identity import resolve_identity
from app.core.reconcile import reconcile
from app.core.health import build_health_observations
from app.storage.database import (
    save_snapshot,
    save_health_observations,
    get_sites,
    load_missing_state,
    save_security_findings,
)


def main():
    now = int(time.time())

    collectors = [
        FixtureCollector("fixtures/aapanel/sites.json"),
        NginxFixtureCollector("fixtures/nginx/vhosts.json"),
        FilesystemFixtureCollector("fixtures/filesystem/directories.json"),
    ]

    result = collect_all(collectors)
    correlations = correlate_sources(result["sources"])

    # Security collection is independent from discovery completeness.
    security_collector = SecurityFixtureCollector(
        "fixtures/security/findings.json"
    )
    security_complete = True
    security_records = []

    try:
        security_records = security_collector.collect()
        result["sources"].append({
            "source_id": security_collector.source_id,
            "source_type": security_collector.source_type,
            "name": security_collector.name,
            "available": True,
            "records": security_records,
        })
    except Exception as exc:
        security_complete = False
        result["sources"].append({
            "source_id": security_collector.source_id,
            "source_type": security_collector.source_type,
            "name": security_collector.name,
            "available": False,
            "records": [],
            "error": str(exc),
        })

    aapanel_source = next(
        (
            source for source in result["sources"]
            if source["source_id"] == "aapanel:primary"
        ),
        None,
    )

    previous = get_sites()
    state = load_missing_state()

    current = []
    evidence = []

    # Existing inventory provides identity fallback when aaPanel is unavailable.
    identity_by_domain = {
        site["domain"].strip().lower(): site["identity"]
        for site in previous
    }

    if aapanel_source and aapanel_source["available"]:
        for site in aapanel_source["records"]:
            identity = resolve_identity(site)

            current_site = {
                **site,
                "identity": identity["identity"],
                "confidence": identity["confidence"],
            }

            current.append(current_site)
            identity_by_domain[site["domain"].strip().lower()] = (
                identity["identity"]
            )

            evidence.append({
                "identity": identity["identity"],
                "source_id": aapanel_source["source_id"],
                "evidence_type": "site_configuration",
                "evidence_key": f'{site["site_id"]}:{site["domain"]}',
                "observed_at": now,
                "details": {
                    "site_id": site["site_id"],
                    "domain": site["domain"],
                    "document_root": site["document_root"],
                    "runtime": site["runtime"],
                    "framework": site.get("framework", "unknown"),
                    "enabled": site["enabled"],
                },
            })

    # Store evidence from each healthy source independently.
    # aaPanel remains the authority for website identity.
    for source in result["sources"]:
        source_id = source["source_id"]

        if source_id == "aapanel:primary" or not source["available"]:
            continue

        evidence_type = {
            "nginx:primary": "nginx_vhost",
            "filesystem:primary": "filesystem_scan",
        }.get(source_id, "source_observation")

        for record in source["records"]:
            domain = record["domain"].strip().lower()
            identity = identity_by_domain.get(domain)

            if not identity:
                continue

            evidence.append({
                "identity": identity,
                "source_id": source_id,
                "evidence_type": evidence_type,
                "evidence_key": domain,
                "observed_at": now,
                "details": record,
            })

    reconciliation, new_state = reconcile(
        previous,
        current,
        state=state,
        complete=result["complete"],
        now=now,
    )

    events = reconciliation["events"]

    if not result["complete"]:
        events.extend(
            f"COLLECTOR_FAILURE:{error}"
            for error in result["errors"]
        )

    save_snapshot(
        reconciliation["active"],
        new_state,
        events,
        complete=result["complete"],
        now=now,
        source_results=result["sources"],
        evidence=evidence,
    )

    health_results = build_health_observations(
        result["sources"],
        correlations,
        reconciliation["active"],
    )
    health_persistence = save_health_observations(health_results, now)

    active_identities = {
        site["domain"].strip().lower(): site["identity"]
        for site in reconciliation["active"]
    }

    scanned_identities = {
        active_identities[record["domain"]]
        for record in security_records
        if record["domain"] in active_identities
    }

    security_findings = (
        analyze_security(security_records, active_identities)
        if security_complete else []
    )

    security_persistence = save_security_findings(
        security_findings,
        now=now,
        complete=security_complete,
        scanned_identities=scanned_identities,
    )

    print("SNAPSHOT:", "COMPLETE" if result["complete"] else "INCOMPLETE")
    print("Active websites:", len(reconciliation["active"]))

    if result["complete"]:
        print("Missing websites:", len(reconciliation["missing"]))
    else:
        print("Missing websites: UNKNOWN (incomplete snapshot)")
        print("Preserved websites:", len(reconciliation["active"]))

    print("Deletion guard:", reconciliation["deletion_guard"])
    print("Source health:", result["source_health"])
    print("Evidence records:", len(evidence))

    print("\n========== WEBSITE HEALTH ==========")
    for health in health_results.values():
        print(f'{health["domain"]}:')
        for dimension, status in health["statuses"].items():
            print(f"  {dimension}: {status}")

    print("Health observations saved:", health_persistence["observations_saved"])
    print("Health change events created:", health_persistence["events_created"])

    print("\n========== SECURITY INTELLIGENCE ==========")
    print("Security scan:", "COMPLETE" if security_complete else "INCOMPLETE")
    print("Scanned websites:", len(scanned_identities))
    print("Findings detected:", len(security_findings))
    print("Findings saved:", security_persistence["findings_saved"])
    print("Findings reopened:", security_persistence["reopened"])
    print("Findings resolved:", security_persistence["resolved"])

    for finding in security_findings:
        print(
            f'  [{finding["severity"].upper()}] '
            f'{finding["domain"]}: {finding["rule_id"]} '
            f'({finding["evidence_key"]})'
        )

    topology = build_topology(result["sources"], now)
    topology_result = save_topology(topology)

    print("\n========== INFRASTRUCTURE TOPOLOGY ==========")
    print("Nodes:", topology_result["nodes"])
    print("Relationships:", topology_result["relationships"])
    print("Upserted relationships:", topology_result["upserted_relationships"])

    print("\n========== CROSS-SOURCE CORRELATION ==========")

    counts = {}

    for item in correlations:
        status = item["status"]
        counts[status] = counts.get(status, 0) + 1

        print(f'{item["domain"]}: {status}')

        if item["conflicts"]:
            print("  Conflicts:", ", ".join(item["conflicts"]))

        if item["unavailable_sources"]:
            print(
                "  Unavailable sources:",
                ", ".join(item["unavailable_sources"]),
            )

    print("Correlation summary:", counts)
    print("Events:", events)


if __name__ == "__main__":
    main()
