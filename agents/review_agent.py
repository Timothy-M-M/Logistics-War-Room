"""Review agent (P6): the adversarial gate. Sees only the leading option and its
evidence (never the reasoning that produced it), looks for a flaw, and reports
its category, evidence, severity and a suggested fix (REQ-31 to REQ-38).
"""

from __future__ import annotations

import json

from . import base

PROMPT = "review.txt"
VERSION = "1.0"


def run(recommendation_input: dict, flaw_categories: list[str]) -> dict:
    user = json.dumps({
        "leading_option": recommendation_input,
        "flaw_categories": flaw_categories,
    }, indent=2)
    hint = {
        "flaw_found": False,
        "category": None,
        "evidence": None,
        "severity": None,
        "suggested_fix": None,
    }
    return base.run("review", PROMPT, VERSION, user, offline_hint=hint)
