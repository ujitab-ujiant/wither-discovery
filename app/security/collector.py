import json
from pathlib import Path

from app.collectors.base import Collector


class SecurityFixtureCollector(Collector):
    name = "security_fixture"
    source_id = "security:primary"
    source_type = "security"

    ALLOWED_CHECKS = {
        "sensitive_file_exposure",
        "file_permission",
        "web_configuration",
    }

    def __init__(self, source):
        self.source = Path(source)

    def collect(self):
        if not self.source.is_file():
            raise FileNotFoundError("Security fixture not found")

        try:
            records = json.loads(self.source.read_text())
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid security JSON") from exc

        if not isinstance(records, list):
            raise ValueError("Security data must be a list")

        seen_domains = set()
        normalized = []

        for record in records:
            if not isinstance(record, dict):
                raise ValueError("Security record must be an object")

            domain = record.get("domain")
            checks = record.get("checks")

            if not isinstance(domain, str) or not domain.strip():
                raise ValueError("Invalid domain")

            domain = domain.strip().lower()

            if domain in seen_domains:
                raise ValueError("Duplicate domain")

            if not isinstance(checks, list):
                raise ValueError("Checks must be a list")

            seen_domains.add(domain)
            normalized_checks = []

            for check in checks:
                if not isinstance(check, dict):
                    raise ValueError("Invalid security check")

                check_type = check.get("type")

                if check_type not in self.ALLOWED_CHECKS:
                    raise ValueError("Unsupported security check")

                normalized_checks.append(dict(check))

            normalized.append({
                "domain": domain,
                "checks": normalized_checks,
            })

        return normalized
