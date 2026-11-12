"""Fixed-schema validation for agent output (SDS 4.3: "Agents return JSON in a
fixed schema and the system checks it before using it").

Each agent role has a declared schema here. Output that fails the check counts
as a failed call: the gate fails closed (REQ-37), and any other agent leaves
the case in a recoverable state and logs the failure (NFR-Q2).
"""

from __future__ import annotations

# role -> schema. "required" maps a field to its expected type (or a tuple of
# accepted types). "enum" restricts a field to a fixed list. "optional" fields
# are validated only when present.
SCHEMAS: dict[str, dict] = {
    "compliance": {
        "required": {"result": str, "passage": str},
        "enum": {"result": ["Pass", "Fail", "Needs human check"]},
        "optional": {"expiry_date": str},
    },
    "market_research": {
        "required": {"note": str},
        "optional": {"low": (int, float), "high": (int, float)},
    },
    "coordinating_award": {
        "required": {"top_supplier": str, "runner_up": str, "rationale": str},
        "optional": {"risk_notes": list},
    },
    "coordinating_recovery": {
        "required": {"kinds": list},
        "enum_each": {"kinds": ["reroute", "expedite", "hold", "absorb"]},
    },
    "proposing": {
        "required": {
            "option_kind": str,
            "extra_cost": (int, float, type(None)),
            "time_effect": (int, float, type(None)),
            "assumptions": list,
            "evidence": str,
        },
        "enum": {"option_kind": ["reroute", "expedite", "hold", "absorb"]},
    },
    "review": {
        "required": {"flaw_found": bool},
        "optional": {
            "category": (str, type(None)),
            "evidence": (str, type(None)),
            "severity": (str, type(None)),
            "suggested_fix": (str, type(None)),
        },
        "enum": {"severity": ["Low", "Medium", "High"]},
    },
    "negotiation": {
        "required": {"suggestions": list},
    },
}


def validate(role: str, obj) -> tuple[bool, list[str]]:
    """Return ``(is_valid, errors)`` for an agent's parsed JSON output."""
    if role not in SCHEMAS:
        return False, [f"unknown role {role}"]
    if not isinstance(obj, dict):
        return False, ["output is not a JSON object"]

    schema = SCHEMAS[role]
    errors: list[str] = []

    for field, typ in schema.get("required", {}).items():
        if field not in obj:
            errors.append(f"missing required field: {field}")
            continue
        if not isinstance(obj[field], typ):
            errors.append(f"field {field} has wrong type")

    for field, typ in schema.get("optional", {}).items():
        if field in obj and not isinstance(obj[field], typ):
            errors.append(f"field {field} has wrong type")

    for field, allowed in schema.get("enum", {}).items():
        if field in obj and obj[field] is not None and obj[field] not in allowed:
            errors.append(f"field {field} must be one of {allowed}")

    for field, allowed in schema.get("enum_each", {}).items():
        if field in obj and isinstance(obj[field], list):
            for value in obj[field]:
                if value is not None and value not in allowed:
                    errors.append(f"field {field} contains invalid value {value!r}")
                    break

    return (not errors), errors
