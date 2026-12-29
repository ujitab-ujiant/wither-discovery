from copy import deepcopy

MISSING_CONFIRMATIONS = 3
MISSING_GRACE_SECONDS = 1800
MASS_DELETION_THRESHOLD = 0.50
MASS_DELETION_MINIMUM = 4


def reconcile(previous, current, state=None, complete=True, now=0):
    state = deepcopy(state or {})
    previous = {site["identity"]: site for site in previous}
    current = {site["identity"]: site for site in current}

    events = []
    result = {
        "active": list(current.values()),
        "missing": [],
        "events": events,
        "deletion_guard": False,
    }

    if not complete:
        result["active"] = list(previous.values())
        result["missing"] = list(previous.values())
        events.append("INCOMPLETE_SNAPSHOT_IGNORED")
        return result, state

    missing_ids = set(previous) - set(current)
    new_ids = set(current) - set(previous)

    missing_ratio = len(missing_ids) / len(previous) if previous else 0

    if (
        len(previous) >= MASS_DELETION_MINIMUM
        and missing_ratio >= MASS_DELETION_THRESHOLD
    ):
        result["deletion_guard"] = True
        result["active"] = list(previous.values()) + [
            site for key, site in current.items() if key not in previous
        ]
        result["missing"] = list(previous.values())
        events.append("MASS_DELETION_GUARD")
        return result, state

    for identity in new_ids:
        events.append(f"WEBSITE_DISCOVERED:{identity}")
        state.pop(identity, None)

    for identity in missing_ids:
        record = state.get(identity)

        if record is None:
            record = {
                "first_missing": now,
                "confirmations": 0,
            }

        record["confirmations"] += 1
        state[identity] = record

        elapsed = now - record["first_missing"]

        if (
            record["confirmations"] >= MISSING_CONFIRMATIONS
            and elapsed >= MISSING_GRACE_SECONDS
        ):
            events.append(f"WEBSITE_MISSING_CONFIRMED:{identity}")
        else:
            result["missing"].append(previous[identity])
            events.append(f"WEBSITE_MISSING_PENDING:{identity}")

    for identity in current:
        state.pop(identity, None)

    return result, state
