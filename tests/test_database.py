import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.storage import database


class DatabasePersistenceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.patch_db = patch.object(database, "DB_PATH", self.db_path)
        self.patch_db.start()
        database.initialize()

    def tearDown(self):
        self.patch_db.stop()
        self.temp_dir.cleanup()

    def make_site(self, identity, site_id, domain):
        return {
            "identity": identity,
            "site_id": site_id,
            "domain": domain,
            "document_root": f"/www/wwwroot/{site_id}",
            "runtime": "php",
            "framework": "Laravel",
            "enabled": True,
            "confidence": "high",
        }

    def test_identity_prevents_site_id_collision(self):
        sites = [
            self.make_site("identity-old", "site-001", "old.example.test"),
            self.make_site("identity-new", "site-001", "new.example.test"),
        ]

        database.save_snapshot(sites, {}, ["TWO_IDENTITIES"], now=100)

        stored = database.get_sites()

        self.assertEqual(len(stored), 2)
        self.assertEqual(
            {site["identity"] for site in stored},
            {"identity-old", "identity-new"},
        )

    def test_missing_state_survives_reload(self):
        site = self.make_site("identity-001", "site-001", "a.example.test")
        state = {
            "identity-002": {
                "first_missing": 100,
                "confirmations": 2,
            }
        }

        database.save_snapshot([site], state, ["MISSING_PENDING"], now=200)

        loaded = database.load_missing_state()

        self.assertEqual(loaded, state)

    def test_incomplete_snapshot_preserves_inventory(self):
        site = self.make_site("identity-001", "site-001", "a.example.test")

        database.save_snapshot([site], {}, ["INITIAL"], now=100)

        database.save_snapshot(
            [],
            {},
            ["INCOMPLETE_SNAPSHOT_IGNORED"],
            complete=False,
            now=200,
        )

        stored = database.get_sites()

        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0]["identity"], "identity-001")

    def test_discovery_events_are_persisted(self):
        site = self.make_site("identity-001", "site-001", "a.example.test")

        database.save_snapshot(
            [site],
            {},
            ["WEBSITE_DISCOVERED:identity-001"],
            now=100,
        )

        events = database.get_events()

        self.assertEqual(len(events), 1)
        self.assertEqual(
            events[0]["event"],
            "WEBSITE_DISCOVERED:identity-001",
        )


if __name__ == "__main__":
    unittest.main()
