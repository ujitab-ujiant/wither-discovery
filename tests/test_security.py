import unittest

from app.security.evaluator import evaluate_finding


class SecurityEvaluatorTests(unittest.TestCase):

    def test_valid_finding_is_created(self):
        finding = evaluate_finding(
            "SENSITIVE_FILE_EXPOSURE",
            {"file": ".env", "exposed": True},
            "identity-001",
        )

        self.assertEqual(finding["severity"], "high")
        self.assertEqual(finding["status"], "open")
        self.assertEqual(finding["identity"], "identity-001")

    def test_unknown_rule_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_finding(
                "UNKNOWN_RULE",
                {},
                "identity-001",
            )

    def test_invalid_identity_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_finding(
                "SENSITIVE_FILE_EXPOSURE",
                {},
                "",
            )

    def test_invalid_evidence_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_finding(
                "SENSITIVE_FILE_EXPOSURE",
                [],
                "identity-001",
            )


if __name__ == "__main__":
    unittest.main()
