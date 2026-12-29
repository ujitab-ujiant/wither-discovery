import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.storage import database


class SecurityPersistenceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"

        self.patch_db = patch.object(database, "DB_PATH", self.db_path)
        self.patch_db.start()
        database.initialize()

        site = {
            "identity": "identity-001",
            "site_id": "site-001",
            "domain": "example.test",
            "document_root": "/www/wwwroot/example",
            "runtime": "php",
            "framework": "Laravel",
            "enabled": True,
            "confidence": "high",
        }

        second_site = {
            **site,
            "identity": "identity-002",
            "site_id": "site-002",
            "domain": "second.example.test",
            "document_root": "/www/wwwroot/second",
        }

        database.save_snapshot(
            [site, second_site], {}, [], now=100
        )

    def tearDown(self):
        self.patch_db.stop()
        self.temp_dir.cleanup()

    def make_finding(self, identity="identity-001", mode="0777"):
        return {
            "identity": identity,
            "rule_id": "INSECURE_FILE_PERMISSION",
            "severity": "high",
            "category": "permission",
            "description": "Sensitive directory has unsafe permissions.",
            "evidence_key": "file_permission:storage",
            "evidence": {
                "type": "file_permission",
                "target": "storage",
                "mode": mode,
                "unsafe": True,
            },
        }

    def save(self, findings, now, complete=True, scanned=None):
        return database.save_security_findings(
            findings,
            now=now,
            complete=complete,
            scanned_identities=scanned,
        )

    def test_initial_finding_is_saved(self):
        result = self.save(
            [self.make_finding()], 200,
            scanned={"identity-001"},
        )

        findings = database.get_security_findings()

        self.assertEqual(result["findings_saved"], 1)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["status"], "open")

    def test_repeated_finding_does_not_duplicate(self):
        self.save([self.make_finding()], 200, scanned={"identity-001"})
        self.save([self.make_finding()], 300, scanned={"identity-001"})

        findings = database.get_security_findings()

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["last_seen"], 300)
        self.assertEqual(len(database.get_security_finding_events()), 1)

    def test_changed_evidence_details_keep_same_identity(self):
        self.save(
            [self.make_finding(mode="0777")],
            200,
            scanned={"identity-001"},
        )

        self.save(
            [self.make_finding(mode="0755")],
            300,
            scanned={"identity-001"},
        )

        findings = database.get_security_findings()

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["evidence"]["mode"], "0755")

    def test_clean_complete_scan_resolves_finding(self):
        self.save([self.make_finding()], 200, scanned={"identity-001"})

        result = self.save(
            [], 300,
            complete=True,
            scanned={"identity-001"},
        )

        findings = database.get_security_findings()

        self.assertEqual(result["resolved"], 1)
        self.assertEqual(findings[0]["status"], "resolved")
        self.assertEqual(findings[0]["resolved_at"], 300)

    def test_resolved_finding_can_reopen(self):
        finding = self.make_finding()

        self.save([finding], 200, scanned={"identity-001"})
        self.save([], 300, scanned={"identity-001"})

        result = self.save(
            [finding], 400,
            scanned={"identity-001"},
        )

        events = database.get_security_finding_events()
        current = database.get_security_findings()[0]

        self.assertEqual(result["reopened"], 1)
        self.assertEqual(current["status"], "open")
        self.assertIsNone(current["resolved_at"])
        self.assertEqual(
            [event["current_status"] for event in events],
            ["open", "resolved", "open"],
        )

    def test_incomplete_scan_does_not_resolve(self):
        self.save([self.make_finding()], 200, scanned={"identity-001"})

        result = self.save(
            [], 300,
            complete=False,
            scanned={"identity-001"},
        )

        self.assertEqual(result["resolved"], 0)
        self.assertEqual(
            database.get_security_findings()[0]["status"],
            "open",
        )

    def test_unscanned_website_is_not_resolved(self):
        self.save(
            [
                self.make_finding("identity-001"),
                self.make_finding("identity-002"),
            ],
            200,
            scanned={"identity-001", "identity-002"},
        )

        self.save(
            [], 300,
            scanned={"identity-001"},
        )

        findings = {
            item["identity"]: item["status"]
            for item in database.get_security_findings()
        }

        self.assertEqual(findings["identity-001"], "resolved")
        self.assertEqual(findings["identity-002"], "open")

    def test_different_evidence_keys_are_separate_findings(self):
        first = self.make_finding()
        second = {
            **first,
            "evidence_key": "file_permission:bootstrap",
            "evidence": {
                "type": "file_permission",
                "target": "bootstrap",
                "mode": "0777",
                "unsafe": True,
            },
        }

        self.save(
            [first, second],
            200,
            scanned={"identity-001"},
        )

        self.assertEqual(len(database.get_security_findings()), 2)

    def test_unknown_identity_is_rejected(self):
        with self.assertRaises(ValueError):
            self.save(
                [self.make_finding("unknown")],
                200,
                scanned={"unknown"},
            )

    def test_event_history_is_append_only(self):
        finding = self.make_finding()

        self.save([finding], 200, scanned={"identity-001"})
        self.save([], 300, scanned={"identity-001"})
        self.save([finding], 400, scanned={"identity-001"})

        events = database.get_security_finding_events()

        self.assertEqual(len(events), 3)
        self.assertEqual(
            [event["current_status"] for event in events],
            ["open", "resolved", "open"],
        )


if __name__ == "__main__":
    unittest.main()
