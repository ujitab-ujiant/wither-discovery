import tempfile
import unittest
import json
from pathlib import Path

from app.collectors.base import Collector
from app.collectors.fixture import FixtureCollector


class CollectorTests(unittest.TestCase):

    def test_fixture_collector_implements_interface(self):
        collector = FixtureCollector("fixtures/aapanel/sites.json")
        self.assertIsInstance(collector, Collector)

    def test_fixture_collector_returns_normalized_sites(self):
        collector = FixtureCollector("fixtures/aapanel/sites.json")
        sites = collector.collect()

        self.assertEqual(len(sites), 3)
        self.assertTrue(all(site["domain"] == site["domain"].lower()
                            for site in sites))

    def test_collector_health(self):
        collector = FixtureCollector("fixtures/aapanel/sites.json")
        health = collector.health()

        self.assertEqual(health["collector"], "fixture")
        self.assertTrue(health["available"])

    def test_invalid_fixture_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "invalid.json"
            source.write_text(json.dumps([{"domain": "invalid"}]))

            collector = FixtureCollector(str(source))

            with self.assertRaises(ValueError):
                collector.collect()


if __name__ == "__main__":
    unittest.main()
