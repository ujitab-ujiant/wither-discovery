import json
import tempfile
import unittest
from pathlib import Path

from app.collectors.base import Collector
from app.collectors.filesystem import FilesystemFixtureCollector


class FilesystemCollectorTests(unittest.TestCase):

    def test_collector_implements_interface(self):
        collector = FilesystemFixtureCollector(
            "fixtures/filesystem/directories.json"
        )
        self.assertIsInstance(collector, Collector)

    def test_source_metadata(self):
        collector = FilesystemFixtureCollector(
            "fixtures/filesystem/directories.json"
        )

        self.assertEqual(collector.source_id, "filesystem:primary")
        self.assertEqual(collector.source_type, "filesystem")

    def test_collects_fixture_records(self):
        records = FilesystemFixtureCollector(
            "fixtures/filesystem/directories.json"
        ).collect()

        self.assertEqual(len(records), 5)

    def test_detects_laravel(self):
        records = FilesystemFixtureCollector(
            "fixtures/filesystem/directories.json"
        ).collect()

        toko = next(item for item in records
                    if item["domain"] == "toko.example.test")

        self.assertEqual(toko["detected_runtime"], "php")
        self.assertEqual(toko["detected_framework"], "laravel")

    def test_detects_node(self):
        records = FilesystemFixtureCollector(
            "fixtures/filesystem/directories.json"
        ).collect()

        api = next(item for item in records
                   if item["domain"] == "api.example.test")

        self.assertEqual(api["detected_runtime"], "node")

    def test_detects_python(self):
        records = FilesystemFixtureCollector(
            "fixtures/filesystem/directories.json"
        ).collect()

        python = next(item for item in records
                      if item["domain"] == "python.example.test")

        self.assertEqual(python["detected_runtime"], "python")

    def test_detects_static_site(self):
        records = FilesystemFixtureCollector(
            "fixtures/filesystem/directories.json"
        ).collect()

        blog = next(item for item in records
                    if item["domain"] == "blog.example.test")

        self.assertEqual(blog["detected_runtime"], "static")

    def test_missing_directory_is_unknown(self):
        records = FilesystemFixtureCollector(
            "fixtures/filesystem/directories.json"
        ).collect()

        missing = next(item for item in records
                       if item["domain"] == "missing.example.test")

        self.assertFalse(missing["exists"])
        self.assertEqual(missing["detected_runtime"], "unknown")

    def test_duplicate_domain_is_rejected(self):
        record = {
            "domain": "example.test",
            "document_root": "/www/wwwroot/example",
            "exists": True,
            "files": ["index.html"],
        }

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "directories.json"
            path.write_text(json.dumps([record, record]))

            with self.assertRaises(ValueError):
                FilesystemFixtureCollector(path).collect()

    def test_path_traversal_is_rejected(self):
        record = {
            "domain": "example.test",
            "document_root": "/www/wwwroot/../etc",
            "exists": True,
            "files": [],
        }

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "directories.json"
            path.write_text(json.dumps([record]))

            with self.assertRaises(ValueError):
                FilesystemFixtureCollector(path).collect()

    def test_invalid_file_indicator_is_rejected(self):
        record = {
            "domain": "example.test",
            "document_root": "/www/wwwroot/example",
            "exists": True,
            "files": ["../../etc/passwd"],
        }

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "directories.json"
            path.write_text(json.dumps([record]))

            with self.assertRaises(ValueError):
                FilesystemFixtureCollector(path).collect()


if __name__ == "__main__":
    unittest.main()
