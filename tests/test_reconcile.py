import unittest
from app.core.reconcile import reconcile


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.old = [{"identity": "old", "domain": "old.test"}]
        self.new = [{"identity": "new", "domain": "new.test"}]

    def test_incomplete_snapshot_never_confirms_deletion(self):
        result, state = reconcile(
            self.old, [], complete=False, now=100
        )
        self.assertEqual(len(result["active"]), 1)
        self.assertIn("INCOMPLETE_SNAPSHOT_IGNORED", result["events"])

    def test_first_missing_snapshot_is_pending(self):
        result, state = reconcile(self.old, [], now=100)
        self.assertEqual(len(result["missing"]), 1)
        self.assertFalse(result["deletion_guard"])

    def test_three_confirmations_and_grace_period_confirm_missing(self):
        _, state = reconcile(self.old, [], now=100)
        _, state = reconcile(self.old, [], state=state, now=1000)
        result, state = reconcile(self.old, [], state=state, now=2000)
        self.assertTrue(any("CONFIRMED" in e for e in result["events"]))

    def test_grace_period_is_required(self):
        _, state = reconcile(self.old, [], now=100)
        _, state = reconcile(self.old, [], state=state, now=200)
        result, state = reconcile(self.old, [], state=state, now=300)
        self.assertTrue(any("PENDING" in e for e in result["events"]))

    def test_missing_confirmed_after_thresholds(self):
        _, state = reconcile(self.old, [], now=100)
        _, state = reconcile(self.old, [], state=state, now=1000)
        result, state = reconcile(self.old, [], state=state, now=2000)
        self.assertTrue(any("CONFIRMED" in e for e in result["events"]))

    def test_mass_deletion_is_blocked(self):
        previous = [
            {"identity": str(i)} for i in range(4)
        ]
        current = [{"identity": "0"}]
        result, state = reconcile(previous, current, now=100)
        self.assertTrue(result["deletion_guard"])
        self.assertEqual(len(result["missing"]), 4)

    def test_new_website_is_discovered(self):
        result, state = reconcile([], self.new, now=100)
        self.assertEqual(len(result["active"]), 1)
        self.assertTrue(any("DISCOVERED" in e for e in result["events"]))

    def test_returning_website_clears_missing_state(self):
        _, state = reconcile(self.old, [], now=100)
        result, state = reconcile(
            self.old, self.old, state=state, now=200
        )
        self.assertNotIn("old", state)
        self.assertEqual(len(result["active"]), 1)


if __name__ == "__main__":
    unittest.main()
