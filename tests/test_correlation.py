import unittest

from app.core.correlation import correlate_sources


class CorrelationTests(unittest.TestCase):

    def setUp(self):
        self.sources = [
            {
                "source_id": "aapanel:primary",
                "available": True,
                "records": [
                    {
                        "domain": "toko.example.test",
                        "document_root": "/www/wwwroot/toko",
                        "runtime": "php",
                        "enabled": True,
                    },
                    {
                        "domain": "api.example.test",
                        "document_root": "/www/wwwroot/api",
                        "enabled": True,
                    },
                ],
            },
            {
                "source_id": "nginx:primary",
                "available": True,
                "records": [
                    {
                        "domain": "toko.example.test",
                        "document_root": "/www/wwwroot/toko",
                        "enabled": True,
                    },
                    {
                        "domain": "unknown.example.test",
                        "document_root": "/www/wwwroot/unknown",
                        "enabled": True,
                    },
                ],
            },
        ]

    def test_matching_records_are_correlated(self):
        results = correlate_sources(self.sources)
        toko = next(item for item in results
                    if item["domain"] == "toko.example.test")

        self.assertEqual(toko["status"], "matched")
        self.assertEqual(len(toko["sources"]), 2)

    def test_aapanel_only_website_is_detected(self):
        results = correlate_sources(self.sources)
        api = next(item for item in results
                   if item["domain"] == "api.example.test")

        self.assertEqual(api["status"], "aapanel_only")

    def test_nginx_only_website_is_detected(self):
        results = correlate_sources(self.sources)
        unknown = next(item for item in results
                       if item["domain"] == "unknown.example.test")

        self.assertEqual(unknown["status"], "nginx_only")

    def test_document_root_mismatch_is_detected(self):
        self.sources[1]["records"][0]["document_root"] = (
            "/www/wwwroot/other"
        )

        results = correlate_sources(self.sources)
        toko = next(item for item in results
                    if item["domain"] == "toko.example.test")

        self.assertEqual(toko["status"], "conflict")
        self.assertIn("DOCUMENT_ROOT_MISMATCH", toko["conflicts"])

    def test_enabled_mismatch_is_detected(self):
        self.sources[1]["records"][0]["enabled"] = False

        results = correlate_sources(self.sources)
        toko = next(item for item in results
                    if item["domain"] == "toko.example.test")

        self.assertIn("ENABLED_STATUS_MISMATCH", toko["conflicts"])

    def test_all_domains_are_accounted_for(self):
        results = correlate_sources(self.sources)
        self.assertEqual(len(results), 3)

    def test_unavailable_source_produces_incomplete_status(self):
        self.sources[1]["available"] = False
        self.sources[1]["records"] = []

        results = correlate_sources(self.sources)
        api = next(item for item in results
                   if item["domain"] == "api.example.test")

        self.assertEqual(api["status"], "incomplete")
        self.assertIn("nginx:primary", api["unavailable_sources"])

    def test_available_source_confirms_one_sided_observation(self):
        results = correlate_sources(self.sources)
        api = next(item for item in results
                   if item["domain"] == "api.example.test")

        self.assertEqual(api["status"], "aapanel_only")
        self.assertEqual(api["unavailable_sources"], [])

    def test_duplicate_domain_in_source_is_detected(self):
        duplicate = dict(self.sources[0]["records"][0])
        self.sources[0]["records"].append(duplicate)

        results = correlate_sources(self.sources)
        toko = next(item for item in results
                    if item["domain"] == "toko.example.test")

        self.assertIn(
            "DUPLICATE_DOMAIN_IN_SOURCE:aapanel:primary",
            toko["conflicts"],
        )
        self.assertEqual(toko["status"], "conflict")


    def add_filesystem_source(self, record):
        self.sources.append({
            "source_id": "filesystem:primary",
            "available": True,
            "records": [record],
        })

    def test_three_sources_match(self):
        self.add_filesystem_source({
            "domain": "toko.example.test",
            "document_root": "/www/wwwroot/toko",
            "exists": True,
            "files": ["artisan", "composer.json"],
            "detected_runtime": "php",
            "detected_framework": "laravel",
        })

        results = correlate_sources(self.sources)
        toko = next(item for item in results
                    if item["domain"] == "toko.example.test")

        self.assertEqual(toko["status"], "matched")

    def test_missing_filesystem_directory_is_detected(self):
        self.add_filesystem_source({
            "domain": "toko.example.test",
            "document_root": "/www/wwwroot/toko",
            "exists": False,
            "files": [],
            "detected_runtime": "unknown",
            "detected_framework": "unknown",
        })

        results = correlate_sources(self.sources)
        toko = next(item for item in results
                    if item["domain"] == "toko.example.test")

        self.assertEqual(toko["status"], "conflict")
        self.assertIn("DIRECTORY_MISSING", toko["conflicts"])

    def test_filesystem_root_mismatch_is_detected(self):
        self.add_filesystem_source({
            "domain": "toko.example.test",
            "document_root": "/www/wwwroot/other",
            "exists": True,
            "files": ["artisan"],
            "detected_runtime": "php",
            "detected_framework": "laravel",
        })

        results = correlate_sources(self.sources)
        toko = next(item for item in results
                    if item["domain"] == "toko.example.test")

        self.assertIn(
            "FILESYSTEM_ROOT_MISMATCH",
            toko["conflicts"],
        )

    def test_runtime_mismatch_is_detected(self):
        self.add_filesystem_source({
            "domain": "toko.example.test",
            "document_root": "/www/wwwroot/toko",
            "exists": True,
            "files": ["package.json"],
            "detected_runtime": "node",
            "detected_framework": "node_application",
        })

        results = correlate_sources(self.sources)
        toko = next(item for item in results
                    if item["domain"] == "toko.example.test")

        self.assertIn("RUNTIME_MISMATCH", toko["conflicts"])

    def test_unavailable_filesystem_is_incomplete(self):
        self.add_filesystem_source({
            "domain": "toko.example.test",
            "document_root": "/www/wwwroot/toko",
            "exists": True,
            "files": ["artisan"],
            "detected_runtime": "php",
            "detected_framework": "laravel",
        })

        self.sources[2]["available"] = False
        self.sources[2]["records"] = []

        results = correlate_sources(self.sources)
        toko = next(item for item in results
                    if item["domain"] == "toko.example.test")

        self.assertEqual(toko["status"], "incomplete")
        self.assertIn(
            "filesystem:primary",
            toko["unavailable_sources"],
        )


if __name__ == "__main__":
    unittest.main()
