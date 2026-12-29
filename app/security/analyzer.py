from app.security.evaluator import evaluate_finding


CHECK_RULES = {
    "sensitive_file_exposure": (
        "SENSITIVE_FILE_EXPOSURE", "exposed", "file"
    ),
    "file_permission": (
        "INSECURE_FILE_PERMISSION", "unsafe", "target"
    ),
    "web_configuration": (
        "DANGEROUS_WEB_CONFIGURATION", "risky", "setting"
    ),
}


def analyze_security(records, identities):
    if not isinstance(records, list):
        raise ValueError("Records must be a list")

    if not isinstance(identities, dict):
        raise ValueError("Identities must be a dictionary")

    findings = []

    for record in records:
        domain = record["domain"]
        identity = identities.get(domain)

        if identity is None:
            continue

        for check in record["checks"]:
            check_type = check["type"]
            mapping = CHECK_RULES.get(check_type)

            if mapping is None:
                continue

            rule_id, risk_field, object_field = mapping

            if check.get(risk_field) is not True:
                continue

            object_key = check.get(object_field)

            if not isinstance(object_key, str) or not object_key.strip():
                raise ValueError(
                    f"Missing stable evidence key for {check_type}"
                )

            finding = evaluate_finding(rule_id, check, identity)
            finding["domain"] = domain
            finding["evidence_key"] = (
                f"{check_type}:{object_key.strip().lower()}"
            )

            findings.append(finding)

    return findings
