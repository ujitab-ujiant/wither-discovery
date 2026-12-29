def collect_all(collectors):
    records = []
    errors = []
    source_health = []
    sources = []

    if not collectors:
        return {
            "records": [],
            "complete": False,
            "errors": ["NO_COLLECTORS_CONFIGURED"],
            "source_health": [],
            "sources": [],
        }

    for collector in collectors:
        name = getattr(collector, "name", collector.__class__.__name__)
        source_id = getattr(collector, "source_id", f"{name}:primary")
        source_type = getattr(collector, "source_type", "unknown")

        try:
            result = collector.collect()

            if not isinstance(result, list):
                raise TypeError("Collector must return a list")

            records.extend(result)

            sources.append({
                "source_id": source_id,
                "source_type": source_type,
                "name": name,
                "available": True,
                "records": result,
            })

            source_health.append({
                "collector": name,
                "available": True,
            })

        except Exception as exc:
            errors.append(f"{name}: {type(exc).__name__}")

            sources.append({
                "source_id": source_id,
                "source_type": source_type,
                "name": name,
                "available": False,
                "records": [],
            })

            source_health.append({
                "collector": name,
                "available": False,
            })

    return {
        "records": records,
        "complete": len(errors) == 0,
        "errors": errors,
        "source_health": source_health,
        "sources": sources,
    }
