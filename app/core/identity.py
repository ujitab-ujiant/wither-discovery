import hashlib
import json


def resolve_identity(site, source="aapanel"):
    site_id = str(site.get("site_id", "")).strip()
    document_root = str(site.get("document_root", "")).strip()
    creation_id = str(site.get("creation_id", "")).strip()

    if not site_id or not document_root:
        raise ValueError("site_id dan document_root wajib tersedia")

    # creation_id membedakan website lama dan website hasil pembuatan ulang.
    # Jika tidak tersedia, identitas hanya bersifat provisional.
    identity_data = {
        "source": source,
        "site_id": site_id,
        "creation_id": creation_id or None,
    }

    raw = json.dumps(identity_data, sort_keys=True)
    fingerprint = hashlib.sha256(raw.encode()).hexdigest()

    return {
        "identity": fingerprint,
        "confidence": "high" if creation_id else "provisional",
        "site_id": site_id,
        "document_root": document_root,
        "domain": str(site.get("domain", "")).strip().lower(),
    }
