import hashlib
import json

from app.storage.database import connect, initialize


def make_node_id(node_type, natural_key):
    raw = f"{node_type}:{natural_key}"
    return hashlib.sha256(raw.encode()).hexdigest()


def build_topology(sources, now):
    nodes = {}
    relationships = []

    def add_node(node_type, natural_key, properties):
        node_id = make_node_id(node_type, natural_key)

        if node_id not in nodes:
            nodes[node_id] = {
                "node_id": node_id,
                "node_type": node_type,
                "natural_key": natural_key,
                "properties": properties,
                "first_seen": now,
                "last_seen": now,
            }
        else:
            nodes[node_id]["properties"].update(properties)
            nodes[node_id]["last_seen"] = now

        return node_id

    def add_relationship(
        source_node,
        target_node,
        relationship_type,
        source_id,
        evidence_key,
        confidence="high",
        details=None,
    ):
        relationships.append({
            "source_node_id": source_node,
            "target_node_id": target_node,
            "relationship_type": relationship_type,
            "source_id": source_id,
            "evidence_key": evidence_key,
            # Confidence describes evidence strength, not website identity.
            "confidence": confidence,
            "observed_at": now,
            "details": details or {},
        })

    for source in sources:
        if not source.get("available", False):
            continue

        source_id = source["source_id"]

        for record in source.get("records", []):
            domain = record["domain"].strip().lower()

            domain_node = add_node(
                "domain", domain, {"domain": domain}
            )

            if source_id == "aapanel:primary":
                root = record["document_root"]
                root_node = add_node(
                    "document_root", root, {"path": root}
                )

                add_relationship(
                    domain_node, root_node, "configured_at",
                    source_id, domain,
                    details={"site_id": record["site_id"]},
                )

            elif source_id == "nginx:primary":
                vhost_key = record["vhost_id"]

                vhost_node = add_node(
                    "nginx_vhost",
                    vhost_key,
                    {
                        "vhost_id": vhost_key,
                        "config_file": record["config_file"],
                        "enabled": record["enabled"],
                    },
                )

                root = record["document_root"]
                root_node = add_node(
                    "document_root", root, {"path": root}
                )

                add_relationship(
                    domain_node, vhost_node, "served_by",
                    source_id, domain,
                )

                add_relationship(
                    vhost_node, root_node, "serves_from",
                    source_id, vhost_key,
                )

            elif source_id == "filesystem:primary":
                root = record["document_root"]
                exists = record["exists"]

                root_node = add_node(
                    "document_root",
                    root,
                    {"path": root, "exists": exists},
                )

                if not exists:
                    add_relationship(
                        domain_node,
                        root_node,
                        "directory_checked",
                        source_id,
                        domain,
                        confidence="high",
                        details={
                            "exists": False,
                            "observation": "filesystem_check",
                        },
                    )
                    continue

                runtime = record.get("detected_runtime", "unknown")
                framework = record.get("detected_framework", "unknown")

                application_key = f"{root}:{runtime}:{framework}"

                application_node = add_node(
                    "application",
                    application_key,
                    {
                        "document_root": root,
                        "runtime": runtime,
                        "framework": framework,
                        "indicators": record.get("files", []),
                    },
                )

                add_relationship(
                    root_node, application_node, "contains",
                    source_id, domain,
                    confidence="high",
                )

                if runtime != "unknown":
                    runtime_node = add_node(
                        "runtime",
                        runtime,
                        {
                            "runtime_kind": runtime,
                            "detection_scope": "application_files",
                            "process_status": "not_checked",
                        },
                    )

                    add_relationship(
                        application_node,
                        runtime_node,
                        "uses_runtime",
                        source_id,
                        domain,
                        confidence="provisional",
                        details={
                            "detection_method": "application_file_indicators",
                            "process_status": "not_checked",
                        },
                    )

    return {
        "nodes": list(nodes.values()),
        "relationships": relationships,
    }


def save_topology(topology):
    initialize()
    upserted_relationships = 0

    with connect() as conn:
        registered_sources = {
            row["source_id"]
            for row in conn.execute(
                "SELECT source_id FROM discovery_sources"
            )
        }

        for node in topology["nodes"]:
            conn.execute("""
                INSERT INTO infrastructure_nodes (
                    node_id, node_type, natural_key,
                    properties_json, first_seen, last_seen
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(node_id) DO UPDATE SET
                    properties_json = excluded.properties_json,
                    last_seen = excluded.last_seen
            """, (
                node["node_id"],
                node["node_type"],
                node["natural_key"],
                json.dumps(node["properties"], sort_keys=True),
                node["first_seen"],
                node["last_seen"],
            ))

        for relationship in topology["relationships"]:
            if relationship["source_id"] not in registered_sources:
                continue

            cursor = conn.execute("""
                INSERT INTO infrastructure_relationships (
                    source_node_id, target_node_id,
                    relationship_type, source_id, evidence_key,
                    confidence, observed_at, details_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(
                    source_node_id, target_node_id,
                    relationship_type, source_id, evidence_key
                ) DO UPDATE SET
                    confidence = excluded.confidence,
                    observed_at = excluded.observed_at,
                    details_json = excluded.details_json
            """, (
                relationship["source_node_id"],
                relationship["target_node_id"],
                relationship["relationship_type"],
                relationship["source_id"],
                relationship["evidence_key"],
                relationship["confidence"],
                relationship["observed_at"],
                json.dumps(relationship["details"], sort_keys=True),
            ))

            if cursor.rowcount:
                upserted_relationships += 1

    return {
        "nodes": len(topology["nodes"]),
        "relationships": len(topology["relationships"]),
        "upserted_relationships": upserted_relationships,
    }
