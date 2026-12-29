DIMENSIONS = (
    "detected",
    "configured",
    "running",
    "reachable",
    "verified",
)


def evaluate_status(observations):
    """
    Evaluates independent website status dimensions.

    True  = TRUE
    False = FALSE
    None / missing = UNKNOWN

    No status is inferred from another dimension.
    """
    if not isinstance(observations, dict):
        raise TypeError("Observations must be a dictionary")

    result = {}

    for dimension in DIMENSIONS:
        value = observations.get(dimension)

        if value is None:
            result[dimension] = "UNKNOWN"
        elif isinstance(value, bool):
            result[dimension] = "TRUE" if value else "FALSE"
        else:
            raise ValueError(
                f"Invalid observation for {dimension}: expected bool or None"
            )

    return result
