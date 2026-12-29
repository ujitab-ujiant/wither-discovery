import json
from pathlib import Path

ALLOWED_RUNTIMES = {
    "php",
    "node",
    "python",
    "go",
    "static",
    "reverse_proxy",
}


def detect_framework(runtime):
    frameworks = {
        "php": "PHP",
        "node": "Node.js",
        "python": "Python",
        "go": "Go",
        "static": "Static",
        "reverse_proxy": "Reverse Proxy",
    }
    return frameworks[runtime]


def load_sites(source):
    path = Path(source)

    if not path.is_file():
        raise ValueError("Fixture source does not exist or is not a file")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid fixture JSON") from exc

    if not isinstance(data, list):
        raise ValueError("Fixture must contain a list")

    normalized = []
    seen_ids = set()
    seen_domains = set()

    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"Record {index} must be an object")

        site_id = item.get("site_id")
        domain = item.get("domain")
        document_root = item.get("document_root")
        runtime = item.get("runtime")
        enabled = item.get("enabled")

        if not all(
            isinstance(value, str) and value.strip()
            for value in (site_id, domain, document_root, runtime)
        ):
            raise ValueError(f"Record {index} has missing or invalid fields")

        site_id = site_id.strip()
        domain = domain.strip().lower()
        document_root = document_root.strip()
        runtime = runtime.strip().lower()

        if not isinstance(enabled, bool):
            raise ValueError(f"Record {index} has invalid enabled value")

        if site_id in seen_ids:
            raise ValueError(f"Duplicate site_id: {site_id}")

        if domain in seen_domains:
            raise ValueError(f"Duplicate domain: {domain}")

        if runtime not in ALLOWED_RUNTIMES:
            raise ValueError(f"Unsupported runtime: {runtime}")

        root = Path(document_root)

        if (
            not root.is_absolute()
            or ".." in root.parts
            or not str(root).startswith("/www/wwwroot/")
            or str(root) == "/www/wwwroot"
        ):
            raise ValueError(f"Invalid document root: {document_root}")

        seen_ids.add(site_id)
        seen_domains.add(domain)

        normalized.append({
            "site_id": site_id,
            "domain": domain,
            "document_root": str(root),
            "runtime": runtime,
            "enabled": enabled,
            "framework": detect_framework(runtime),
        })

    return normalized
