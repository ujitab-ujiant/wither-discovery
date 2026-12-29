import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.storage import database
from app.core.status import evaluate_status


class HealthPersistenceTests(unittest.TestCase):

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

        database.save_snapshot(
            [site],
            {},
            [],
            now=100,
        )

    def tearDown(self):
        self.patch_db.stop()
        self.temp_dir.cleanup()

    def make_result(self, detected=True):
        observations = {
            "detected": detected,
            "configured": True,
            "running": None,
            "reachable": None,
            "verified": True,
        }

        return {
            "identity": "identity-001",
            "domain": "example.test",
            "observations": observations,
            "statuses": evaluate_status(observations),
            "observed_sources": [
                "aapanel:primary",
                "nginx:primary",
            ],
        }

    def test_all_dimensions_are_persisted(self):
        result = self.make_result()

        summary = database.save_health_observations(
            {"identity-001": result},
            now=200,
        )

        self.assertEqual(summary["observations_saved"], 5)
        self.assertEqual(summary["events_created"], 0)
        self.assertEqual(len(database.get_health_observations()), 5)

    def test_first_known_observation_is_baseline(self):
        database.save_health_observations(
            {"identity-001": self.make_result(True)},
            now=200,
        )

        self.assertEqual(database.get_health_events(), [])

    def test_true_to_false_creates_event(self):
        database.save_health_observations(
            {"identity-001": self.make_result(True)},
            now=200,
        )

        summary = database.save_health_observations(
            {"identity-001": self.make_result(False)},
            now=300,
        )

        events = database.get_health_events("identity-001")

        self.assertEqual(summary["events_created"], 1)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["dimension"], "detected")
        self.assertEqual(events[0]["previous_status"], "TRUE")
        self.assertEqual(events[0]["current_status"], "FALSE")

    def test_false_to_true_creates_event(self):
        database.save_health_observations(
            {"identity-001": self.make_result(False)},
            now=200,
        )

        database.save_health_observations(
            {"identity-001": self.make_result(True)},
            now=300,
        )

        events = database.get_health_events("identity-001")

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["previous_status"], "FALSE")
        self.assertEqual(events[0]["current_status"], "TRUE")

    def test_unknown_does_not_create_event_or_erase_known_state(self):
        database.save_health_observations(
            {"identity-001": self.make_result(True)},
            now=200,
        )

        database.save_health_observations(
            {"identity-001": self.make_result(None)},
            now=300,
        )

        events = database.get_health_events("identity-001")
        latest = database.get_latest_health("identity-001")

        self.assertEqual(events, [])
        self.assertEqual(latest["detected"]["status"], "TRUE")

        observations = database.get_health_observations("identity-001")
        detected = [
            item for item in observations
            if item["dimension"] == "detected"
        ]

        self.assertEqual(
            [item["status"] for item in detected],
            ["TRUE", "UNKNOWN"],
        )

    def test_true_unknown_false_creates_one_transition(self):
        database.save_health_observations(
            {"identity-001": self.make_result(True)},
            now=200,
        )

        database.save_health_observations(
            {"identity-001": self.make_result(None)},
            now=300,
        )

        database.save_health_observations(
            {"identity-001": self.make_result(False)},
            now=400,
        )

        events = database.get_health_events("identity-001")

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["previous_status"], "TRUE")
        self.assertEqual(events[0]["current_status"], "FALSE")

    def test_same_status_does_not_create_duplicate_event(self):
        database.save_health_observations(
            {"identity-001": self.make_result(True)},
            now=200,
        )

        database.save_health_observations(
            {"identity-001": self.make_result(True)},
            now=300,
        )

        self.assertEqual(database.get_health_events(), [])

    def test_observation_history_is_append_only(self):
        database.save_health_observations(
            {"identity-001": self.make_result(True)},
            now=200,
        )

        database.save_health_observations(
            {"identity-001": self.make_result(False)},
            now=300,
        )

        observations = database.get_health_observations("identity-001")

        self.assertEqual(len(observations), 10)

    def test_unknown_only_has_no_latest_known_status(self):
        database.save_health_observations(
            {"identity-001": self.make_result(None)},
            now=200,
        )

        latest = database.get_latest_health("identity-001")

        self.assertNotIn("detected", latest)
        self.assertEqual(latest["configured"]["status"], "TRUE")
        self.assertEqual(latest["verified"]["status"], "TRUE")

    def test_unknown_identity_is_rejected(self):
        with self.assertRaises(Exception):
            database.save_health_observations(
                {"unknown": {
                    **self.make_result(),
                    "identity": "unknown",
                }},
                now=200,
            )


if __name__ == "__main__":
    unittest.main()
