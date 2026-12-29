import unittest

from app.core.status import evaluate_status


class StatusEvaluatorTests(unittest.TestCase):

    def test_missing_evidence_is_unknown(self):
        result = evaluate_status({})
        self.assertTrue(all(value == "UNKNOWN" for value in result.values()))

    def test_all_positive_evidence(self):
        result = evaluate_status({
            "detected": True,
            "configured": True,
            "running": True,
            "reachable": True,
            "verified": True,
        })
        self.assertTrue(all(value == "TRUE" for value in result.values()))

    def test_status_dimensions_are_independent(self):
        result = evaluate_status({
            "detected": True,
            "configured": True,
            "running": False,
        })
        self.assertEqual(result["detected"], "TRUE")
        self.assertEqual(result["configured"], "TRUE")
        self.assertEqual(result["running"], "FALSE")
        self.assertEqual(result["reachable"], "UNKNOWN")
        self.assertEqual(result["verified"], "UNKNOWN")

    def test_explicit_unknown_is_supported(self):
        result = evaluate_status({"running": None})
        self.assertEqual(result["running"], "UNKNOWN")

    def test_invalid_observation_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_status({"running": "probably"})

    def test_non_dictionary_is_rejected(self):
        with self.assertRaises(TypeError):
            evaluate_status(["running", True])


if __name__ == "__main__":
    unittest.main()
