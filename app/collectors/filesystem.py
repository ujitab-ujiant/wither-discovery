import json
from pathlib import Path

from app.collectors.base import Collector


class FilesystemFixtureCollector(Collector):
    name = "filesystem_fixture"
    source_id = "filesystem:primary"
    source_type = "filesystem"

    ALLOWED_FILES = {
        "artisan",
        "composer.json",
        "public/index.php",
        "index.php",
        "package.json",
        "server.js",
        "requirements.txt",
        "pyproject.toml",
        "main.py",
        "go.mod",
        "index.html",
    }

    def __init__(self, source):
        self.source = Path(source)

    def collect(self):
        if not self.source.is_file():
            raise FileNotFoundError("Filesystem fixture not found")

        try:
            records = json.loads(self.source.read_text())
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid filesystem JSON") from exc

        if not isinstance(records, list):
            raise ValueError("Filesystem data must be a list")

        seen_domains = set()
        normalized = []

        for record in records:
            if not isinstance(record, dict):
                raise ValueError("Filesystem record must be an object")

            required = ("domain", "document_root", "exists", "files")

            for field in required:
                if field not in record:
                    raise ValueError(f"Missing field: {field}")

            domain = record["domain"]
            document_root = record["document_root"]
            exists = record["exists"]
            files = record["files"]

            if not isinstance(domain, str) or not domain.strip():
                raise ValueError("Invalid domain")

            if not isinstance(document_root, str) or not document_root.strip():
                raise ValueError("Invalid document_root")

            if not isinstance(exists, bool):
                raise ValueError("exists must be boolean")

            if not isinstance(files, list):
                raise ValueError("files must be a list")

            domain = domain.strip().lower()
            document_root = document_root.strip()

            path = Path(document_root)

            if not path.is_absolute():
                raise ValueError("Document root must be absolute")

            if not document_root.startswith("/www/wwwroot/"):
                raise ValueError("Invalid document root")

            if ".." in path.parts:
                raise ValueError("Path traversal in document root")

            if document_root == "/www/wwwroot/":
                raise ValueError("Document root cannot be empty")

            if domain in seen_domains:
                raise ValueError("Duplicate domain")

            seen_domains.add(domain)

            for filename in files:
                if not isinstance(filename, str):
                    raise ValueError("Invalid file indicator")

                if filename not in self.ALLOWED_FILES:
                    raise ValueError(f"Unsupported file indicator: {filename}")

            if not exists and files:
                raise ValueError("Missing directory cannot contain file indicators")

            runtime = "unknown"
            framework = "unknown"

            if exists:
                file_set = set(files)

                if "artisan" in file_set:
                    runtime = "php"
                    framework = "laravel"

                elif "composer.json" in file_set or "index.php" in file_set:
                    runtime = "php"
                    framework = "composer_or_native_php"

                elif "package.json" in file_set:
                    runtime = "node"
                    framework = "node_application"

                elif "requirements.txt" in file_set or "pyproject.toml" in file_set:
                    runtime = "python"
                    framework = "python_application"

                elif "go.mod" in file_set:
                    runtime = "go"
                    framework = "go_application"

                elif "index.html" in file_set:
                    runtime = "static"
                    framework = "static_html"

            normalized.append({
                "domain": domain,
                "document_root": document_root,
                "exists": exists,
                "files": files,
                "detected_runtime": runtime,
                "detected_framework": framework,
            })

        return normalized
