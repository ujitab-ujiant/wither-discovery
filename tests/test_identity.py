import unittest
from app.core.identity import resolve_identity


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.site = {
            "site_id": "123",
            "creation_id": "created-001",
            "document_root": "/www/wwwroot/example",
            "domain": "old.example.test",
        }

    def test_domain_change_preserves_identity(self):
        first = resolve_identity(self.site)
        changed = {**self.site, "domain": "new.example.test"}
        second = resolve_identity(changed)

        self.assertEqual(first["identity"], second["identity"])

    def test_recreation_gets_new_identity(self):
        first = resolve_identity(self.site)
        recreated = {**self.site, "creation_id": "created-002"}
        second = resolve_identity(recreated)

        self.assertNotEqual(first["identity"], second["identity"])

    def test_reused_site_id_with_new_creation_id(self):
        first = resolve_identity(self.site)
        reused = {
            **self.site,
            "creation_id": "created-003",
            "document_root": "/www/wwwroot/another",
        }
        second = resolve_identity(reused)

        self.assertNotEqual(first["identity"], second["identity"])

    def test_missing_creation_id_is_provisional(self):
        site = {**self.site}
        site.pop("creation_id")
        result = resolve_identity(site)

        self.assertEqual(result["confidence"], "provisional")

    def test_missing_site_id_is_rejected(self):
        site = {**self.site, "site_id": ""}
        with self.assertRaises(ValueError):
            resolve_identity(site)


if __name__ == "__main__":
    unittest.main()
