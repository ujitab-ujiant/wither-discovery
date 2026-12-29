import unittest

from app.core.health import build_health_observations


class HealthObservationTests(unittest.TestCase):

    def setUp(self):
        self.websites = [
            {"identity": "id-toko", "domain": "toko.example.test"},
            {"identity": "id-blog", "domain": "blog.example.test"},
            {"identity": "id-missing", "domain": "missing.example.test"},
        ]

        self.sources = [
            {
                "source_id": "aapanel:primary",
                "available": True,
                "records": [
                    {"domain": "toko.example.test"},
                    {"domain": "blog.example.test"},
                ],
            },
            {
                "source_id": "nginx:primary",
                "available": True,
                "records": [
                    {"domain": "toko.example.test"},
                ],
            },
            {
                "source_id": "filesystem:primary",
                "available": True,
                "records": [
                    {"domain": "toko.example.test"},
                    {"domain": "blog.example.test"},
                    {"domain": "missing.example.test"},
                ],
            },
        ]

        self.correlations = [
            {"domain": "toko.example.test", "status": "matched"},
            {"domain": "blog.example.test", "status": "aapanel_filesystem_only"},
            {"domain": "missing.example.test", "status": "conflict"},
        ]

    def test_matched_website(self):
        results = build_health_observations(
            self.sources, self.correlations, self.websites
        )

        result = results["id-toko"]

        self.assertEqual(result["observations"]["detected"], True)
        self.assertEqual(result["observations"]["configured"], True)
        self.assertEqual(result["observations"]["running"], None)
        self.assertEqual(result["observations"]["reachable"], None)
        self.assertEqual(result["observations"]["verified"], True)

    def test_partial_configuration_is_false_when_sources_are_complete(self):
        results = build_health_observations(
            self.sources, self.correlations, self.websites
        )

        result = results["id-blog"]

        self.assertEqual(result["observations"]["detected"], True)
        self.assertEqual(result["observations"]["configured"], False)
        self.assertEqual(result["observations"]["verified"], None)

    def test_conflict_is_not_verified(self):
        results = build_health_observations(
            self.sources, self.correlations, self.websites
        )

        result = results["id-missing"]

        self.assertEqual(result["observations"]["detected"], True)
        self.assertEqual(result["observations"]["verified"], False)

    def test_unavailable_source_does_not_create_false_negative(self):
        sources = [dict(source) for source in self.sources]
        sources[1] = {
            **sources[1],
            "available": False,
            "records": [],
        }

        results = build_health_observations(
            sources, self.correlations, self.websites
        )

        result = results["id-blog"]

        self.assertIsNone(result["observations"]["configured"])

    def test_running_and_reachable_remain_unknown(self):
        results = build_health_observations(
            self.sources, self.correlations, self.websites
        )

        for result in results.values():
            self.assertEqual(result["statuses"]["running"], "UNKNOWN")
            self.assertEqual(result["statuses"]["reachable"], "UNKNOWN")

    def test_no_observation_with_incomplete_sources_is_unknown(self):
        sources = [
            {
                "source_id": "aapanel:primary",
                "available": False,
                "records": [],
            },
            {
                "source_id": "nginx:primary",
                "available": True,
                "records": [],
            },
            {
                "source_id": "filesystem:primary",
                "available": True,
                "records": [],
            },
        ]

        results = build_health_observations(
            sources, [], self.websites
        )

        self.assertIsNone(
            results["id-toko"]["observations"]["detected"]
        )


if __name__ == "__main__":
    unittest.main()
