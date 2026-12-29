import json
import sqlite3
from pathlib import Path

DB_PATH = Path("data/inventory-v2.db")


from contextlib import contextmanager


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def initialize():
    with connect() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS websites (
                identity TEXT PRIMARY KEY,
                site_id TEXT NOT NULL,
                domain TEXT NOT NULL,
                document_root TEXT NOT NULL,
                runtime TEXT NOT NULL,
                framework TEXT NOT NULL,
                enabled INTEGER NOT NULL,
                confidence TEXT NOT NULL DEFAULT 'provisional',
                first_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                last_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS missing_state (
                identity TEXT PRIMARY KEY,
                first_missing INTEGER NOT NULL,
                confirmations INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS discovery_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_time INTEGER NOT NULL,
                complete INTEGER NOT NULL,
                discovered INTEGER NOT NULL,
                missing INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS inventory_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                event TEXT NOT NULL,
                FOREIGN KEY(run_id) REFERENCES discovery_runs(id)
            );

            CREATE TABLE IF NOT EXISTS discovery_sources (
                source_id TEXT PRIMARY KEY,
                source_type TEXT NOT NULL,
                name TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                last_attempt_at INTEGER,
                last_success_at INTEGER,
                last_status TEXT NOT NULL DEFAULT 'unknown',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS website_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                identity TEXT NOT NULL,
                source_id TEXT NOT NULL,
                evidence_type TEXT NOT NULL,
                evidence_key TEXT NOT NULL,
                observed_at INTEGER NOT NULL,
                details_json TEXT NOT NULL,
                FOREIGN KEY(identity) REFERENCES websites(identity),
                FOREIGN KEY(source_id) REFERENCES discovery_sources(source_id)
            );

            CREATE TABLE IF NOT EXISTS infrastructure_nodes (
                node_id TEXT PRIMARY KEY,
                node_type TEXT NOT NULL,
                natural_key TEXT NOT NULL,
                properties_json TEXT NOT NULL,
                first_seen INTEGER NOT NULL,
                last_seen INTEGER NOT NULL,
                UNIQUE(node_type, natural_key)
            );

            CREATE TABLE IF NOT EXISTS infrastructure_relationships (
                relationship_id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_node_id TEXT NOT NULL,
                target_node_id TEXT NOT NULL,
                relationship_type TEXT NOT NULL,
                source_id TEXT NOT NULL,
                evidence_key TEXT NOT NULL,
                confidence TEXT NOT NULL,
                observed_at INTEGER NOT NULL,
                details_json TEXT NOT NULL,
                UNIQUE(
                    source_node_id,
                    target_node_id,
                    relationship_type,
                    source_id,
                    evidence_key
                ),
                FOREIGN KEY(source_node_id)
                    REFERENCES infrastructure_nodes(node_id),
                FOREIGN KEY(target_node_id)
                    REFERENCES infrastructure_nodes(node_id),
                FOREIGN KEY(source_id)
                    REFERENCES discovery_sources(source_id)
            );

            CREATE INDEX IF NOT EXISTS idx_topology_node_type
                ON infrastructure_nodes(node_type);

            CREATE INDEX IF NOT EXISTS idx_topology_relationship_source
                ON infrastructure_relationships(source_node_id);

            CREATE INDEX IF NOT EXISTS idx_topology_relationship_target
                ON infrastructure_relationships(target_node_id);

            CREATE INDEX IF NOT EXISTS idx_evidence_identity
                ON website_evidence(identity);

            CREATE INDEX IF NOT EXISTS idx_evidence_source
                ON website_evidence(source_id);

            CREATE TABLE IF NOT EXISTS website_health_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                identity TEXT NOT NULL,
                dimension TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('TRUE', 'FALSE', 'UNKNOWN')
                ),
                observed_at INTEGER NOT NULL,
                evidence_sources_json TEXT NOT NULL,
                details_json TEXT NOT NULL,
                FOREIGN KEY(identity) REFERENCES websites(identity)
            );

            CREATE TABLE IF NOT EXISTS health_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                identity TEXT NOT NULL,
                dimension TEXT NOT NULL,
                previous_status TEXT NOT NULL CHECK (
                    previous_status IN ('TRUE', 'FALSE')
                ),
                current_status TEXT NOT NULL CHECK (
                    current_status IN ('TRUE', 'FALSE')
                ),
                observation_id INTEGER NOT NULL,
                changed_at INTEGER NOT NULL,
                FOREIGN KEY(identity) REFERENCES websites(identity),
                FOREIGN KEY(observation_id)
                    REFERENCES website_health_observations(id)
            );

            CREATE INDEX IF NOT EXISTS idx_health_identity_dimension
                ON website_health_observations(identity, dimension, observed_at);

            CREATE INDEX IF NOT EXISTS idx_health_events_identity
                ON health_events(identity, changed_at);

            CREATE TABLE IF NOT EXISTS security_findings (
                finding_id TEXT PRIMARY KEY,
                identity TEXT NOT NULL,
                rule_id TEXT NOT NULL,
                severity TEXT NOT NULL CHECK (
                    severity IN (
                        'informational', 'low', 'medium', 'high', 'critical'
                    )
                ),
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                evidence_key TEXT NOT NULL,
                evidence_json TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('open', 'resolved')
                ),
                first_seen INTEGER NOT NULL,
                last_seen INTEGER NOT NULL,
                resolved_at INTEGER,
                FOREIGN KEY(identity) REFERENCES websites(identity),
                UNIQUE(identity, rule_id, evidence_key)
            );

            CREATE TABLE IF NOT EXISTS security_finding_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                finding_id TEXT NOT NULL,
                previous_status TEXT,
                current_status TEXT NOT NULL CHECK (
                    current_status IN ('open', 'resolved')
                ),
                changed_at INTEGER NOT NULL,
                FOREIGN KEY(finding_id)
                    REFERENCES security_findings(finding_id)
            );

            CREATE INDEX IF NOT EXISTS idx_security_findings_identity
                ON security_findings(identity);

            CREATE INDEX IF NOT EXISTS idx_security_findings_status
                ON security_findings(status);

            CREATE INDEX IF NOT EXISTS idx_security_events_finding
                ON security_finding_events(finding_id);
        """)


def save_snapshot(
    active,
    missing_state,
    events,
    complete=True,
    now=0,
    source_results=None,
    evidence=None,
):
    initialize()
    source_results = source_results or []
    evidence = evidence or []

    with connect() as conn:
        cursor = conn.execute("""
            INSERT INTO discovery_runs
            (run_time, complete, discovered, missing)
            VALUES (?, ?, ?, ?)
        """, (
            now,
            int(complete),
            len(active),
            len(missing_state),
        ))
        run_id = cursor.lastrowid

        # Registry mencatat keberhasilan maupun kegagalan setiap sumber.
        for source in source_results:
            available = bool(source["available"])

            conn.execute("""
                INSERT INTO discovery_sources (
                    source_id, source_type, name, enabled,
                    last_attempt_at, last_success_at, last_status,
                    updated_at
                )
                VALUES (?, ?, ?, 1, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(source_id) DO UPDATE SET
                    source_type=excluded.source_type,
                    name=excluded.name,
                    enabled=1,
                    last_attempt_at=excluded.last_attempt_at,
                    last_success_at=CASE
                        WHEN excluded.last_status = 'healthy'
                        THEN excluded.last_success_at
                        ELSE discovery_sources.last_success_at
                    END,
                    last_status=excluded.last_status,
                    updated_at=CURRENT_TIMESTAMP
            """, (
                source["source_id"],
                source["source_type"],
                source["name"],
                now,
                now if available else None,
                "healthy" if available else "failed",
            ))

        if complete:
            for site in active:
                conn.execute("""
                    INSERT INTO websites (
                        identity, site_id, domain, document_root,
                        runtime, framework, enabled, confidence
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(identity) DO UPDATE SET
                        site_id=excluded.site_id,
                        domain=excluded.domain,
                        document_root=excluded.document_root,
                        runtime=excluded.runtime,
                        framework=excluded.framework,
                        enabled=excluded.enabled,
                        confidence=excluded.confidence,
                        last_seen=CURRENT_TIMESTAMP
                """, (
                    site["identity"],
                    site["site_id"],
                    site["domain"],
                    site["document_root"],
                    site["runtime"],
                    site["framework"],
                    int(site["enabled"]),
                    site.get("confidence", "provisional"),
                ))

            conn.execute("DELETE FROM missing_state")

            for identity, record in missing_state.items():
                conn.execute("""
                    INSERT INTO missing_state
                    (identity, first_missing, confirmations)
                    VALUES (?, ?, ?)
                """, (
                    identity,
                    record["first_missing"],
                    record["confirmations"],
                ))

        # Evidence from healthy sources can persist during incomplete runs.
        # Only attach it to websites and sources already registered.
        for item in evidence:
            if not complete:
                website_exists = conn.execute(
                    "SELECT 1 FROM websites WHERE identity = ?",
                    (item["identity"],),
                ).fetchone()
                source_exists = conn.execute(
                    "SELECT 1 FROM discovery_sources WHERE source_id = ?",
                    (item["source_id"],),
                ).fetchone()

                if not website_exists or not source_exists:
                    continue

            conn.execute("""
                INSERT INTO website_evidence (
                    identity, source_id, evidence_type,
                    evidence_key, observed_at, details_json
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                item["identity"],
                item["source_id"],
                item["evidence_type"],
                item["evidence_key"],
                item["observed_at"],
                json.dumps(item["details"], sort_keys=True),
            ))

        for event in events:
            conn.execute("""
                INSERT INTO inventory_events (run_id, event)
                VALUES (?, ?)
            """, (run_id, event))


def get_sites():
    initialize()
    with connect() as conn:
        return [
            dict(row) for row in conn.execute(
                "SELECT * FROM websites ORDER BY domain"
            )
        ]


def load_missing_state():
    initialize()
    with connect() as conn:
        rows = conn.execute("SELECT * FROM missing_state").fetchall()
        return {
            row["identity"]: {
                "first_missing": row["first_missing"],
                "confirmations": row["confirmations"],
            }
            for row in rows
        }


def get_events():
    initialize()
    with connect() as conn:
        return [
            dict(row) for row in conn.execute(
                "SELECT * FROM inventory_events ORDER BY id"
            )
        ]


def get_sources():
    initialize()
    with connect() as conn:
        return [
            dict(row) for row in conn.execute(
                "SELECT * FROM discovery_sources ORDER BY source_id"
            )
        ]


def get_evidence(identity=None):
    initialize()
    with connect() as conn:
        if identity is None:
            rows = conn.execute(
                "SELECT * FROM website_evidence ORDER BY id"
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT * FROM website_evidence
                   WHERE identity = ? ORDER BY id""",
                (identity,),
            ).fetchall()

        result = []
        for row in rows:
            item = dict(row)
            item["details"] = json.loads(item.pop("details_json"))
            result.append(item)

        return result


def save_health_observations(results, now):
    """
    Append health observations and detect transitions between known states.

    UNKNOWN is persisted but never replaces the previous known state.
    The first known observation establishes a baseline, not an event.
    """
    initialize()

    valid_statuses = {"TRUE", "FALSE", "UNKNOWN"}
    dimensions = {
        "detected",
        "configured",
        "running",
        "reachable",
        "verified",
    }

    saved = 0
    events_created = 0

    with connect() as conn:
        for identity, result in results.items():
            if result.get("identity") != identity:
                raise ValueError("Health result identity mismatch")

            statuses = result.get("statuses")
            observations = result.get("observations")

            if not isinstance(statuses, dict):
                raise ValueError("Health statuses must be a dictionary")

            if not isinstance(observations, dict):
                raise ValueError("Health observations must be a dictionary")

            if set(statuses) != dimensions:
                raise ValueError("Health dimensions do not match expected dimensions")

            evidence_sources = result.get("observed_sources", [])

            if not isinstance(evidence_sources, list):
                raise ValueError("observed_sources must be a list")

            for dimension in sorted(dimensions):
                current_status = statuses[dimension]

                if current_status not in valid_statuses:
                    raise ValueError(f"Invalid health status: {current_status}")

                raw_value = observations.get(dimension)

                expected = (
                    "UNKNOWN" if raw_value is None
                    else "TRUE" if raw_value is True
                    else "FALSE" if raw_value is False
                    else None
                )

                if expected is None or expected != current_status:
                    raise ValueError(
                        f"Observation/status mismatch for {identity}:{dimension}"
                    )

                previous = conn.execute("""
                    SELECT status
                    FROM website_health_observations
                    WHERE identity = ?
                      AND dimension = ?
                      AND status IN ('TRUE', 'FALSE')
                    ORDER BY observed_at DESC, id DESC
                    LIMIT 1
                """, (identity, dimension)).fetchone()

                cursor = conn.execute("""
                    INSERT INTO website_health_observations (
                        identity,
                        dimension,
                        status,
                        observed_at,
                        evidence_sources_json,
                        details_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    identity,
                    dimension,
                    current_status,
                    now,
                    json.dumps(sorted(set(evidence_sources))),
                    json.dumps({
                        "value": raw_value,
                        "domain": result.get("domain"),
                    }, sort_keys=True),
                ))

                saved += 1

                if (
                    current_status != "UNKNOWN"
                    and previous is not None
                    and previous["status"] != current_status
                ):
                    conn.execute("""
                        INSERT INTO health_events (
                            identity,
                            dimension,
                            previous_status,
                            current_status,
                            observation_id,
                            changed_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        identity,
                        dimension,
                        previous["status"],
                        current_status,
                        cursor.lastrowid,
                        now,
                    ))

                    events_created += 1

    return {
        "observations_saved": saved,
        "events_created": events_created,
    }


def get_health_observations(identity=None):
    initialize()

    with connect() as conn:
        if identity is None:
            rows = conn.execute("""
                SELECT * FROM website_health_observations
                ORDER BY observed_at, id
            """).fetchall()
        else:
            rows = conn.execute("""
                SELECT * FROM website_health_observations
                WHERE identity = ?
                ORDER BY observed_at, id
            """, (identity,)).fetchall()

        result = []

        for row in rows:
            item = dict(row)
            item["evidence_sources"] = json.loads(
                item.pop("evidence_sources_json")
            )
            item["details"] = json.loads(item.pop("details_json"))
            result.append(item)

        return result


def get_health_events(identity=None):
    initialize()

    with connect() as conn:
        if identity is None:
            rows = conn.execute("""
                SELECT * FROM health_events ORDER BY changed_at, id
            """).fetchall()
        else:
            rows = conn.execute("""
                SELECT * FROM health_events
                WHERE identity = ?
                ORDER BY changed_at, id
            """, (identity,)).fetchall()

        return [dict(row) for row in rows]


def get_latest_health(identity):
    initialize()

    with connect() as conn:
        rows = conn.execute("""
            SELECT h.dimension, h.status, h.observed_at
            FROM website_health_observations h
            JOIN (
                SELECT dimension, MAX(id) AS latest_id
                FROM website_health_observations
                WHERE identity = ?
                  AND status IN ('TRUE', 'FALSE')
                GROUP BY dimension
            ) latest ON latest.latest_id = h.id
            WHERE h.identity = ?
        """, (identity, identity)).fetchall()

        return {
            row["dimension"]: {
                "status": row["status"],
                "observed_at": row["observed_at"],
            }
            for row in rows
        }



def save_security_findings(
    findings,
    now=0,
    complete=True,
    scanned_identities=None,
):
    import hashlib

    initialize()

    if not isinstance(findings, list):
        raise ValueError("Findings must be a list")

    if not isinstance(complete, bool):
        raise ValueError("Complete must be boolean")

    if scanned_identities is None:
        scanned_identities = set()

    if not isinstance(scanned_identities, (set, list, tuple)):
        raise ValueError("scanned_identities must be a collection")

    scanned_identities = set(scanned_identities)

    if any(not isinstance(item, str) or not item for item in scanned_identities):
        raise ValueError("Invalid scanned identity")

    required = {
        "identity", "rule_id", "severity", "category",
        "description", "evidence", "evidence_key",
    }

    prepared = []

    for finding in findings:
        if not isinstance(finding, dict):
            raise ValueError("Finding must be a dictionary")

        if not required.issubset(finding):
            raise ValueError("Incomplete finding")

        identity = finding["identity"]
        rule_id = finding["rule_id"]
        evidence = finding["evidence"]
        evidence_key = finding["evidence_key"]

        if not isinstance(identity, str) or not identity.strip():
            raise ValueError("Invalid identity")

        if not isinstance(rule_id, str) or not rule_id.strip():
            raise ValueError("Invalid rule ID")

        if not isinstance(evidence, dict):
            raise ValueError("Invalid evidence")

        if not isinstance(evidence_key, str) or not evidence_key.strip():
            raise ValueError("Invalid evidence key")

        evidence_json = json.dumps(
            evidence, sort_keys=True, separators=(",", ":")
        )

        stable_key = evidence_key.strip().lower()

        finding_id = hashlib.sha256(
            f"{identity}:{rule_id}:{stable_key}".encode()
        ).hexdigest()

        prepared.append({
            "finding_id": finding_id,
            "identity": identity,
            "rule_id": rule_id,
            "severity": finding["severity"],
            "category": finding["category"],
            "description": finding["description"],
            "evidence_key": stable_key,
            "evidence_json": evidence_json,
        })

    if len({item["finding_id"] for item in prepared}) != len(prepared):
        raise ValueError("Duplicate finding in batch")

    if any(item["identity"] not in scanned_identities for item in prepared):
        scanned_identities.update(item["identity"] for item in prepared)

    saved = 0
    reopened = 0
    resolved = 0

    with connect() as conn:
        for identity in scanned_identities:
            exists = conn.execute(
                "SELECT 1 FROM websites WHERE identity = ?",
                (identity,),
            ).fetchone()

            if exists is None:
                raise ValueError(f"Unknown scanned identity: {identity}")

        for item in prepared:
            existing = conn.execute("""
                SELECT status FROM security_findings
                WHERE finding_id = ?
            """, (item["finding_id"],)).fetchone()

            if existing is None:
                conn.execute("""
                    INSERT INTO security_findings (
                        finding_id, identity, rule_id, severity,
                        category, description, evidence_key,
                        evidence_json, status, first_seen, last_seen
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?)
                """, (
                    item["finding_id"], item["identity"],
                    item["rule_id"], item["severity"],
                    item["category"], item["description"],
                    item["evidence_key"], item["evidence_json"],
                    now, now,
                ))

                conn.execute("""
                    INSERT INTO security_finding_events (
                        finding_id, previous_status,
                        current_status, changed_at
                    )
                    VALUES (?, NULL, 'open', ?)
                """, (item["finding_id"], now))

            else:
                if existing["status"] == "resolved":
                    reopened += 1

                    conn.execute("""
                        INSERT INTO security_finding_events (
                            finding_id, previous_status,
                            current_status, changed_at
                        )
                        VALUES (?, 'resolved', 'open', ?)
                    """, (item["finding_id"], now))

                conn.execute("""
                    UPDATE security_findings
                    SET severity = ?,
                        category = ?,
                        description = ?,
                        evidence_json = ?,
                        status = 'open',
                        last_seen = ?,
                        resolved_at = NULL
                    WHERE finding_id = ?
                """, (
                    item["severity"], item["category"],
                    item["description"], item["evidence_json"],
                    now, item["finding_id"],
                ))

            saved += 1

        if complete and scanned_identities:
            active_ids = {
                item["finding_id"]
                for item in prepared
                if item["identity"] in scanned_identities
            }

            placeholders = ",".join("?" for _ in scanned_identities)

            rows = conn.execute(f"""
                SELECT finding_id
                FROM security_findings
                WHERE status = 'open'
                  AND identity IN ({placeholders})
            """, tuple(scanned_identities)).fetchall()

            for row in rows:
                if row["finding_id"] in active_ids:
                    continue

                conn.execute("""
                    UPDATE security_findings
                    SET status = 'resolved', resolved_at = ?
                    WHERE finding_id = ?
                """, (now, row["finding_id"]))

                conn.execute("""
                    INSERT INTO security_finding_events (
                        finding_id, previous_status,
                        current_status, changed_at
                    )
                    VALUES (?, 'open', 'resolved', ?)
                """, (row["finding_id"], now))

                resolved += 1

    return {
        "findings_saved": saved,
        "reopened": reopened,
        "resolved": resolved,
    }


def get_security_findings(identity=None, status=None):
    initialize()

    query = "SELECT * FROM security_findings WHERE 1=1"
    params = []

    if identity is not None:
        query += " AND identity = ?"
        params.append(identity)

    if status is not None:
        query += " AND status = ?"
        params.append(status)

    query += " ORDER BY first_seen, finding_id"

    with connect() as conn:
        rows = conn.execute(query, params).fetchall()

    results = []

    for row in rows:
        item = dict(row)
        item["evidence"] = json.loads(item.pop("evidence_json"))
        results.append(item)

    return results


def get_security_finding_events(finding_id=None):
    initialize()

    query = "SELECT * FROM security_finding_events"
    params = []

    if finding_id is not None:
        query += " WHERE finding_id = ?"
        params.append(finding_id)

    query += " ORDER BY changed_at, id"

    with connect() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]
