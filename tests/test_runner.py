import unittest

from app.collectors.runner import collect_all


class GoodCollector:
    name = "good"

    def collect(self):
        return [{"site_id": "site-001"}]


class FailedCollector:
    name = "failed"

    def collect(self):
        raise RuntimeError("synthetic failure")


class InvalidCollector:
    name = "invalid"

    def collect(self):
        return {"site_id": "site-001"}


class RunnerTests(unittest.TestCase):

    def test_all_collectors_success(self):
        result = collect_all([GoodCollector()])

        self.assertTrue(result["complete"])
        self.assertEqual(len(result["records"]), 1)
        self.assertEqual(result["errors"], [])

    def test_failed_collector_marks_snapshot_incomplete(self):
        result = collect_all([
            GoodCollector(),
            FailedCollector(),
        ])

        self.assertFalse(result["complete"])
        self.assertEqual(len(result["records"]), 1)
        self.assertEqual(len(result["errors"]), 1)

    def test_invalid_return_marks_snapshot_incomplete(self):
        result = collect_all([InvalidCollector()])

        self.assertFalse(result["complete"])
        self.assertEqual(result["records"], [])

    def test_no_collectors_is_incomplete(self):
        result = collect_all([])

        self.assertFalse(result["complete"])
        self.assertEqual(result["records"], [])

    def test_source_health_tracks_each_collector(self):
        result = collect_all([
            GoodCollector(),
            FailedCollector(),
        ])

        self.assertTrue(result["source_health"][0]["available"])
        self.assertFalse(result["source_health"][1]["available"])


if __name__ == "__main__":
    unittest.main()
