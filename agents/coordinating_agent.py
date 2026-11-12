"""Coordinating agent (P3 and P5).

Two modes: drafting the award recommendation from the ranked bids, and choosing
which proposing agents a recovery incident needs.
"""

from __future__ import annotations

import json

from . import base

AWARD_PROMPT = "coordinating_award.txt"
RECOVERY_PROMPT = "coordinating_recovery.txt"
VERSION = "1.0"


def run_award(top_bid: dict, runner_up: dict, components: dict, flags: dict) -> dict:
    user = json.dumps({
        "top_bid": top_bid,
        "runner_up": runner_up,
        "value_for_money_components": components,
        "flags": flags,
    }, indent=2)
    hint = {
        "top_supplier": top_bid.get("supplier_name", ""),
        "runner_up": runner_up.get("supplier_name", ""),
        "rationale": "The leading bid offers the best value for money on the combined technical, benchmark, price and delivery scores.",
        "risk_notes": [],
    }
    return base.run("coordinating_award", AWARD_PROMPT, VERSION, user, offline_hint=hint)


def run_recovery(incident: dict, shipments: list) -> dict:
    user = json.dumps({"incident": incident, "shipments": shipments}, indent=2)
    hint = {"kinds": ["reroute", "expedite"]}
    return base.run("coordinating_recovery", RECOVERY_PROMPT, VERSION, user, offline_hint=hint)
