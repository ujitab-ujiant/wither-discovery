import json
import tempfile
import unittest
from pathlib import Path

from app.security.collector import SecurityFixtureCollector


class SecurityCollectorTests(unittest.TestCase):

    def test_collects_security_fixture(self):
        collector = SecurityFixtureCollector(
            "fixtures/security/findings.json"
        )

        records = collector.collect()

        self.assertEqual(len(records), 3)
        self.assertEqual(records[0]["domain"], "toko.example.test")
        self.assertEqual(len(records[0]["checks"]), 2)

    def test_source_metadata(self):
        collector = SecurityFixtureCollector(
            "fixtures/security/findings.json"
        )

        self.assertEqual(collector.source_id, "security:primary")
        self.assertEqual(collector.source_type, "security")

    def test_duplicate_domain_is_rejected(self):
        data = [
            {"domain": "example.test", "checks": []},
            {"domain": "EXAMPLE.TEST", "checks": []},
        ]

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.json"
            path.write_text(json.dumps(data))

            collector = SecurityFixtureCollector(path)

            with self.assertRaises(ValueError):
                collector.collect()

    def test_unsupported_check_is_rejected(self):
        data = [
            {
                "domain": "example.test",
                "checks": [{"type": "unknown_check"}],
            }
        ]

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.json"
            path.write_text(json.dumps(data))

            collector = SecurityFixtureCollector(path)

            with self.assertRaises(ValueError):
                collector.collect()

    def test_invalid_checks_are_rejected(self):
        data = [{"domain": "example.test", "checks": "invalid"}]

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.json"
            path.write_text(json.dumps(data))

            collector = SecurityFixtureCollector(path)

            with self.assertRaises(ValueError):
                collector.collect()


if __name__ == "__main__":
    unittest.main()
