"""Proposing agents (P5): one option per kind — reroute, expedite, hold or
absorb the cost. Each returns extra cost, time effect, assumptions and evidence.
"""

from __future__ import annotations

import json

from . import base

PROMPT = "proposing.txt"
VERSION = "1.0"

KINDS = ["reroute", "expedite", "hold", "absorb"]


def run(kind: str, incident: dict, shipments: list) -> dict:
    user = json.dumps({"option_kind": kind, "incident": incident,
                       "shipments": shipments}, indent=2)
    hint = {
        "option_kind": kind,
        "extra_cost": 0.0,
        "time_effect": 0.0,
        "assumptions": ["Deterministic offline stand-in; no live model available."],
        "evidence": "Offline stand-in",
    }
    return base.run("proposing", PROMPT, VERSION, user, offline_hint=hint)
