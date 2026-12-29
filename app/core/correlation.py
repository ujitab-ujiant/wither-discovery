def correlate_sources(sources):
    """
    Correlate aaPanel, Nginx, and filesystem observations by domain.

    aaPanel remains authoritative for website identity.
    Other sources provide independent verification.
    """

    source_ids = {source["source_id"] for source in sources}

    expected_sources = {
        "aapanel:primary",
        "nginx:primary",
    }

    # Keep compatibility with two-source test scenarios.
    if "filesystem:primary" in source_ids:
        expected_sources.add("filesystem:primary")

    grouped = {}
    unavailable_sources = set()

    for source in sources:
        source_id = source["source_id"]

        if source.get("available", True) is False:
            unavailable_sources.add(source_id)

        for record in source.get("records", []):
            domain = record["domain"].strip().lower()
            grouped.setdefault(domain, {})
            grouped[domain].setdefault(source_id, []).append(record)

    results = []

    for domain, observations in sorted(grouped.items()):
        aapanel_records = observations.get("aapanel:primary", [])
        nginx_records = observations.get("nginx:primary", [])
        filesystem_records = observations.get("filesystem:primary", [])

        aapanel = aapanel_records[0] if aapanel_records else None
        nginx = nginx_records[0] if nginx_records else None
        filesystem = filesystem_records[0] if filesystem_records else None

        conflicts = []

        for source_id, records in observations.items():
            if len(records) > 1:
                conflicts.append(
                    "DUPLICATE_DOMAIN_IN_SOURCE:" + source_id
                )

        if aapanel and nginx:
            if aapanel["document_root"] != nginx["document_root"]:
                conflicts.append("DOCUMENT_ROOT_MISMATCH")

            if aapanel["enabled"] != nginx["enabled"]:
                conflicts.append("ENABLED_STATUS_MISMATCH")

        if filesystem:
            if filesystem["exists"] is False:
                conflicts.append("DIRECTORY_MISSING")

            elif filesystem["exists"] is True and aapanel:
                if filesystem["document_root"] != aapanel["document_root"]:
                    conflicts.append("FILESYSTEM_ROOT_MISMATCH")

                detected_runtime = filesystem.get(
                    "detected_runtime", "unknown"
                )

                configured_runtime = aapanel.get("runtime", "unknown")

                if (
                    detected_runtime != "unknown"
                    and configured_runtime != "unknown"
                    and detected_runtime != configured_runtime
                ):
                    conflicts.append("RUNTIME_MISMATCH")

        missing_sources = expected_sources - set(observations.keys())

        affected_unavailable = sorted(
            missing_sources & unavailable_sources
        )

        if affected_unavailable:
            status = "incomplete"
        elif conflicts:
            status = "conflict"
        elif (
            aapanel
            and nginx
            and (
                "filesystem:primary" not in expected_sources
                or filesystem
            )
        ):
            status = "matched"
        elif aapanel and nginx:
            status = "aapanel_nginx_only"
        elif aapanel and filesystem:
            status = "aapanel_filesystem_only"
        elif nginx and filesystem:
            status = "nginx_filesystem_only"
        elif aapanel:
            status = "aapanel_only"
        elif nginx:
            status = "nginx_only"
        elif filesystem:
            status = "filesystem_only"
        else:
            continue

        results.append({
            "domain": domain,
            "status": status,
            "conflicts": conflicts,
            "sources": sorted(observations.keys()),
            "unavailable_sources": affected_unavailable,
            "aapanel": aapanel,
            "nginx": nginx,
            "filesystem": filesystem,
        })

    return results
