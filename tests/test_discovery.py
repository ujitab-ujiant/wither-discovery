import json
import tempfile
import unittest
from pathlib import Path

from app.core.discovery import load_sites


class DiscoveryTests(unittest.TestCase):

    def load_fixture(self, data):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sites.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            return load_sites(path)

    def valid_site(self):
        return {
            "site_id": "site-001",
            "domain": "example.test",
            "document_root": "/www/wwwroot/example",
            "runtime": "php",
            "enabled": True,
        }

    def test_valid_sites_are_discovered(self):
        sites = self.load_fixture([self.valid_site()])
        self.assertEqual(len(sites), 1)
        self.assertEqual(sites[0]["domain"], "example.test")

    def test_unsupported_runtime_is_rejected(self):
        site = self.valid_site()
        site["runtime"] = "unknown"

        with self.assertRaisesRegex(ValueError, "Unsupported runtime"):
            self.load_fixture([site])

    def test_path_traversal_is_rejected(self):
        site = self.valid_site()
        site["document_root"] = "/www/wwwroot/../etc"

        with self.assertRaisesRegex(ValueError, "Invalid document root"):
            self.load_fixture([site])

    def test_missing_identity_is_rejected(self):
        site = self.valid_site()
        del site["site_id"]

        with self.assertRaisesRegex(ValueError, "missing or invalid fields"):
            self.load_fixture([site])

    def test_duplicate_site_id_is_rejected(self):
        first = self.valid_site()
        second = self.valid_site()
        second["domain"] = "other.example.test"

        with self.assertRaisesRegex(ValueError, "Duplicate site_id"):
            self.load_fixture([first, second])

    def test_duplicate_domain_is_rejected(self):
        first = self.valid_site()
        second = self.valid_site()
        second["site_id"] = "site-002"

        with self.assertRaisesRegex(ValueError, "Duplicate domain"):
            self.load_fixture([first, second])

    def test_invalid_enabled_value_is_rejected(self):
        site = self.valid_site()
        site["enabled"] = "yes"

        with self.assertRaisesRegex(ValueError, "invalid enabled"):
            self.load_fixture([site])


if __name__ == "__main__":
    unittest.main()
