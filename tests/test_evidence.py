import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.storage import database


class EvidencePersistenceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.patch_db = patch.object(database, "DB_PATH", self.db_path)
        self.patch_db.start()
        database.initialize()

    def tearDown(self):
        self.patch_db.stop()
        self.temp_dir.cleanup()

    def make_site(self):
        return {
            "identity": "identity-001",
            "site_id": "site-001",
            "domain": "example.test",
            "document_root": "/www/wwwroot/example",
            "runtime": "php",
            "framework": "Laravel",
            "enabled": True,
            "confidence": "high",
        }

    def make_source(self, available=True):
        return {
            "source_id": "aapanel:primary",
            "source_type": "control_panel",
            "name": "fixture",
            "available": available,
        }

    def make_evidence(self, observed_at=100):
        return {
            "identity": "identity-001",
            "source_id": "aapanel:primary",
            "evidence_type": "site_configuration",
            "evidence_key": "site-001:example.test",
            "observed_at": observed_at,
            "details": {
                "domain": "example.test",
                "runtime": "php",
            },
        }

    def test_source_registry_records_success(self):
        database.save_snapshot(
            [self.make_site()],
            {},
            [],
            now=100,
            source_results=[self.make_source(True)],
        )

        sources = database.get_sources()

        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]["source_id"], "aapanel:primary")
        self.assertEqual(sources[0]["last_status"], "healthy")
        self.assertEqual(sources[0]["last_success_at"], 100)

    def test_source_registry_records_failure_without_erasing_success(self):
        database.save_snapshot(
            [self.make_site()],
            {},
            [],
            now=100,
            source_results=[self.make_source(True)],
        )

        database.save_snapshot(
            [],
            {},
            [],
            complete=False,
            now=200,
            source_results=[self.make_source(False)],
        )

        source = database.get_sources()[0]

        self.assertEqual(source["last_status"], "failed")
        self.assertEqual(source["last_attempt_at"], 200)
        self.assertEqual(source["last_success_at"], 100)

    def test_evidence_is_persisted_and_decoded(self):
        database.save_snapshot(
            [self.make_site()],
            {},
            [],
            now=100,
            source_results=[self.make_source()],
            evidence=[self.make_evidence()],
        )

        evidence = database.get_evidence("identity-001")

        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["source_id"], "aapanel:primary")
        self.assertEqual(
            evidence[0]["details"]["domain"],
            "example.test",
        )

    def test_evidence_history_is_not_overwritten(self):
        database.save_snapshot(
            [self.make_site()],
            {},
            [],
            now=100,
            source_results=[self.make_source()],
            evidence=[self.make_evidence(100)],
        )

        database.save_snapshot(
            [self.make_site()],
            {},
            [],
            now=200,
            source_results=[self.make_source()],
            evidence=[self.make_evidence(200)],
        )

        evidence = database.get_evidence("identity-001")

        self.assertEqual(len(evidence), 2)
        self.assertEqual(
            [item["observed_at"] for item in evidence],
            [100, 200],
        )

    def test_evidence_requires_registered_website_and_source(self):
        with self.assertRaises(Exception):
            database.save_snapshot(
                [],
                {},
                [],
                now=100,
                evidence=[self.make_evidence()],
            )


    def test_evidence_persists_during_incomplete_snapshot(self):
        database.save_snapshot(
            [self.make_site()],
            {},
            [],
            now=100,
            source_results=[self.make_source()],
        )

        database.save_snapshot(
            [],
            {},
            [],
            complete=False,
            now=200,
            source_results=[self.make_source()],
            evidence=[self.make_evidence(200)],
        )

        evidence = database.get_evidence("identity-001")

        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["observed_at"], 200)
        self.assertEqual(len(database.get_sites()), 1)

    def test_incomplete_snapshot_skips_evidence_for_unknown_website(self):
        database.save_snapshot(
            [],
            {},
            [],
            now=100,
            source_results=[self.make_source()],
        )

        unknown_evidence = self.make_evidence(200)
        unknown_evidence["identity"] = "unknown-identity"

        database.save_snapshot(
            [],
            {},
            [],
            complete=False,
            now=200,
            source_results=[self.make_source()],
            evidence=[unknown_evidence],
        )

        self.assertEqual(database.get_evidence(), [])


if __name__ == "__main__":
    unittest.main()
