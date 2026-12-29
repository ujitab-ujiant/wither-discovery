import json
import tempfile
import unittest
from pathlib import Path

from app.collectors.base import Collector
from app.collectors.nginx import NginxFixtureCollector


class NginxCollectorTests(unittest.TestCase):

    def test_collector_implements_interface(self):
        collector = NginxFixtureCollector("fixtures/nginx/vhosts.json")
        self.assertIsInstance(collector, Collector)

    def test_collects_normalized_vhosts(self):
        collector = NginxFixtureCollector("fixtures/nginx/vhosts.json")
        records = collector.collect()

        self.assertEqual(len(records), 3)
        self.assertEqual(records[0]["domain"], "toko.example.test")
        self.assertEqual(records[0]["document_root"], "/www/wwwroot/toko")

    def test_source_metadata(self):
        collector = NginxFixtureCollector("fixtures/nginx/vhosts.json")

        self.assertEqual(collector.source_id, "nginx:primary")
        self.assertEqual(collector.source_type, "web_server")

    def test_duplicate_domain_is_rejected(self):
        record = {
            "vhost_id": "vhost-001",
            "domain": "example.test",
            "document_root": "/www/wwwroot/example",
            "config_file": "/www/server/panel/vhost/nginx/example.conf",
            "enabled": True,
        }

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "vhosts.json"
            path.write_text(json.dumps([record, record]))

            with self.assertRaises(ValueError):
                NginxFixtureCollector(path).collect()

    def test_invalid_path_is_rejected(self):
        record = {
            "vhost_id": "vhost-001",
            "domain": "example.test",
            "document_root": "/etc",
            "config_file": "/www/server/panel/vhost/nginx/example.conf",
            "enabled": True,
        }

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "vhosts.json"
            path.write_text(json.dumps([record]))

            with self.assertRaises(ValueError):
                NginxFixtureCollector(path).collect()

    def test_invalid_json_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "vhosts.json"
            path.write_text("{invalid json")

            with self.assertRaises(ValueError):
                NginxFixtureCollector(path).collect()


if __name__ == "__main__":
    unittest.main()
