from app.core.status import evaluate_status

EXPECTED_SOURCES = {
    "aapanel:primary",
    "nginx:primary",
    "filesystem:primary",
}


def build_health_observations(sources, correlations, websites):
    source_map = {
        source["source_id"]: source
        for source in sources
    }

    correlation_map = {
        item["domain"].strip().lower(): item
        for item in correlations
    }

    records_by_source = {}

    for source_id in EXPECTED_SOURCES:
        source = source_map.get(source_id)

        records_by_source[source_id] = {
            record["domain"].strip().lower()
            for record in source.get("records", [])
        } if source and source.get("available", False) else None

    all_sources_available = all(
        records_by_source[source_id] is not None
        for source_id in EXPECTED_SOURCES
    )

    results = {}

    for website in websites:
        identity = website["identity"]
        domain = website["domain"].strip().lower()

        observed_sources = [
            source_id
            for source_id, domains in records_by_source.items()
            if domains is not None and domain in domains
        ]

        detected = (
            True if observed_sources
            else False if all_sources_available
            else None
        )

        aapanel_domains = records_by_source["aapanel:primary"]
        nginx_domains = records_by_source["nginx:primary"]

        if aapanel_domains is not None and nginx_domains is not None:
            configured = (
                domain in aapanel_domains
                and domain in nginx_domains
            )
        else:
            configured = None

        correlation = correlation_map.get(domain)

        if correlation is None:
            verified = None
        elif correlation["status"] == "matched":
            verified = True
        elif correlation["status"] == "conflict":
            verified = False
        else:
            verified = None

        observations = {
            "detected": detected,
            "configured": configured,
            "running": None,
            "reachable": None,
            "verified": verified,
        }

        results[identity] = {
            "identity": identity,
            "domain": domain,
            "observations": observations,
            "statuses": evaluate_status(observations),
            "observed_sources": sorted(observed_sources),
        }

    return results
