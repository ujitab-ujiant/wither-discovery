import unittest

from app.security.analyzer import analyze_security


class SecurityAnalyzerTests(unittest.TestCase):

    def setUp(self):
        self.identities = {
            "toko.example.test": "identity-001",
            "api.example.test": "identity-002",
            "blog.example.test": "identity-003",
        }

    def test_detects_all_fixture_findings(self):
        from app.security.collector import SecurityFixtureCollector

        records = SecurityFixtureCollector(
            "fixtures/security/findings.json"
        ).collect()

        findings = analyze_security(records, self.identities)

        self.assertEqual(len(findings), 3)

        rule_ids = {item["rule_id"] for item in findings}

        self.assertEqual(rule_ids, {
            "SENSITIVE_FILE_EXPOSURE",
            "INSECURE_FILE_PERMISSION",
            "DANGEROUS_WEB_CONFIGURATION",
        })

    def test_safe_observation_creates_no_finding(self):
        records = [{
            "domain": "toko.example.test",
            "checks": [{
                "type": "sensitive_file_exposure",
                "file": ".env",
                "exposed": False,
            }],
        }]

        findings = analyze_security(records, self.identities)

        self.assertEqual(findings, [])

    def test_unknown_domain_is_skipped(self):
        records = [{
            "domain": "unknown.example.test",
            "checks": [{
                "type": "sensitive_file_exposure",
                "exposed": True,
            }],
        }]

        findings = analyze_security(records, self.identities)

        self.assertEqual(findings, [])

    def test_empty_checks_create_no_finding(self):
        records = [{
            "domain": "blog.example.test",
            "checks": [],
        }]

        findings = analyze_security(records, self.identities)

        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main()
