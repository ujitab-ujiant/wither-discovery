from app.security.rules import RULES


VALID_SEVERITIES = {
    "informational",
    "low",
    "medium",
    "high",
    "critical",
}


def evaluate_finding(rule_id, evidence, identity):
    if rule_id not in RULES:
        raise ValueError(f"Unknown security rule: {rule_id}")

    if not isinstance(identity, str) or not identity.strip():
        raise ValueError("Identity must be a non-empty string")

    if not isinstance(evidence, dict):
        raise ValueError("Evidence must be a dictionary")

    rule = RULES[rule_id]

    severity = rule["severity"]

    if severity not in VALID_SEVERITIES:
        raise ValueError("Invalid rule severity")

    return {
        "identity": identity,
        "rule_id": rule_id,
        "severity": severity,
        "category": rule["category"],
        "description": rule["description"],
        "status": "open",
        "evidence": evidence,
    }
