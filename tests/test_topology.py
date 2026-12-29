import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.storage import database
from app.core.topology import build_topology, save_topology


class TopologyTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.patch_db = patch.object(database, "DB_PATH", self.db_path)
        self.patch_db.start()
        database.initialize()

    def tearDown(self):
        self.patch_db.stop()
        self.temp_dir.cleanup()

    def sources(self):
        return [
            {
                "source_id": "aapanel:primary",
                "available": True,
                "records": [{
                    "site_id": "site-001",
                    "domain": "example.test",
                    "document_root": "/www/wwwroot/example",
                }],
            },
            {
                "source_id": "nginx:primary",
                "available": True,
                "records": [{
                    "vhost_id": "vhost-001",
                    "domain": "example.test",
                    "document_root": "/www/wwwroot/example",
                    "config_file": "/www/server/panel/vhost/nginx/example.conf",
                    "enabled": True,
                }],
            },
            {
                "source_id": "filesystem:primary",
                "available": True,
                "records": [{
                    "domain": "example.test",
                    "document_root": "/www/wwwroot/example",
                    "exists": True,
                    "files": ["package.json"],
                    "detected_runtime": "node",
                    "detected_framework": "node_application",
                }],
            },
        ]

    def register_sources(self, sources, now=100):
        database.save_snapshot(
            [], {}, [], now=now,
            source_results=[
                {
                    "source_id": source["source_id"],
                    "source_type": "test",
                    "name": source["source_id"],
                    "available": source["available"],
                }
                for source in sources
            ],
        )

    def test_builds_expected_nodes_and_relationships(self):
        topology = build_topology(self.sources(), 100)

        self.assertEqual(len(topology["nodes"]), 5)
        self.assertEqual(len(topology["relationships"]), 5)

        types = {node["node_type"] for node in topology["nodes"]}
        self.assertEqual(
            types,
            {"domain", "document_root", "nginx_vhost",
             "application", "runtime"},
        )

    def test_unavailable_source_is_ignored(self):
        sources = self.sources()
        sources[2]["available"] = False

        topology = build_topology(sources, 100)

        self.assertNotIn(
            "runtime",
            {node["node_type"] for node in topology["nodes"]},
        )

    def test_persists_topology_and_timestamps(self):
        sources = self.sources()
        self.register_sources(sources)

        topology = build_topology(sources, 100)
        save_topology(topology)

        with database.connect() as conn:
            nodes = conn.execute(
                "SELECT * FROM infrastructure_nodes"
            ).fetchall()
            relationships = conn.execute(
                "SELECT * FROM infrastructure_relationships"
            ).fetchall()

        self.assertEqual(len(nodes), 5)
        self.assertEqual(len(relationships), 5)
        self.assertTrue(all(row["first_seen"] == 100 for row in nodes))
        self.assertTrue(all(row["last_seen"] == 100 for row in nodes))

    def test_repeated_discovery_does_not_duplicate_records(self):
        sources = self.sources()
        self.register_sources(sources)

        save_topology(build_topology(sources, 100))
        save_topology(build_topology(sources, 200))

        with database.connect() as conn:
            node_count = conn.execute(
                "SELECT COUNT(*) FROM infrastructure_nodes"
            ).fetchone()[0]

            relationship_count = conn.execute(
                "SELECT COUNT(*) FROM infrastructure_relationships"
            ).fetchone()[0]

            timestamps = conn.execute(
                "SELECT first_seen, last_seen FROM infrastructure_nodes"
            ).fetchall()

        self.assertEqual(node_count, 5)
        self.assertEqual(relationship_count, 5)
        self.assertTrue(all(row["first_seen"] == 100 for row in timestamps))
        self.assertTrue(all(row["last_seen"] == 200 for row in timestamps))


    def test_missing_directory_has_explicit_negative_relationship(self):
        sources = [{
            "source_id": "filesystem:primary",
            "available": True,
            "records": [{
                "domain": "missing.example.test",
                "document_root": "/www/wwwroot/missing",
                "exists": False,
                "files": [],
                "detected_runtime": "unknown",
                "detected_framework": "unknown",
            }],
        }]

        topology = build_topology(sources, 100)

        self.assertEqual(len(topology["relationships"]), 1)
        relationship = topology["relationships"][0]

        self.assertEqual(
            relationship["relationship_type"],
            "directory_checked",
        )
        self.assertEqual(
            relationship["details"]["exists"],
            False,
        )

    def test_runtime_relationship_is_provisional(self):
        topology = build_topology(self.sources(), 100)

        runtime_relationships = [
            relation for relation in topology["relationships"]
            if relation["relationship_type"] == "uses_runtime"
        ]

        self.assertTrue(runtime_relationships)
        self.assertTrue(all(
            relation["confidence"] == "provisional"
            for relation in runtime_relationships
        ))

        runtime_nodes = [
            node for node in topology["nodes"]
            if node["node_type"] == "runtime"
        ]

        self.assertTrue(all(
            node["properties"]["process_status"] == "not_checked"
            for node in runtime_nodes
        ))


if __name__ == "__main__":
    unittest.main()
