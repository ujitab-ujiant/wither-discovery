import json
from pathlib import Path

from app.collectors.base import Collector


class NginxFixtureCollector(Collector):
    name = "nginx_fixture"
    source_id = "nginx:primary"
    source_type = "web_server"

    def __init__(self, source):
        self.source = Path(source)

    def collect(self):
        if not self.source.is_file():
            raise FileNotFoundError("Nginx fixture not found")

        try:
            records = json.loads(self.source.read_text())
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid Nginx JSON") from exc

        if not isinstance(records, list):
            raise ValueError("Nginx data must be a list")

        seen_ids = set()
        seen_domains = set()
        normalized = []

        for record in records:
            if not isinstance(record, dict):
                raise ValueError("Nginx record must be an object")

            required = (
                "vhost_id",
                "domain",
                "document_root",
                "config_file",
                "enabled",
            )

            for field in required:
                if field not in record:
                    raise ValueError(f"Missing field: {field}")

            for field in required[:4]:
                if not isinstance(record[field], str) or not record[field].strip():
                    raise ValueError(f"Invalid field: {field}")

            if not isinstance(record["enabled"], bool):
                raise ValueError("enabled must be boolean")

            vhost_id = record["vhost_id"].strip()
            domain = record["domain"].strip().lower()
            document_root = record["document_root"].strip()
            config_file = record["config_file"].strip()

            if not document_root.startswith("/www/wwwroot/"):
                raise ValueError("Invalid document root")

            if ".." in Path(document_root).parts:
                raise ValueError("Path traversal in document root")

            if not config_file.startswith("/www/server/panel/vhost/nginx/"):
                raise ValueError("Invalid Nginx config path")

            if ".." in Path(config_file).parts:
                raise ValueError("Path traversal in config path")

            if vhost_id in seen_ids:
                raise ValueError("Duplicate vhost_id")

            if domain in seen_domains:
                raise ValueError("Duplicate domain")

            seen_ids.add(vhost_id)
            seen_domains.add(domain)

            normalized.append({
                "vhost_id": vhost_id,
                "domain": domain,
                "document_root": document_root,
                "config_file": config_file,
                "enabled": record["enabled"],
            })

        return normalized
