"""Market research agent (P3): supplies reference price ranges for a bid line.

It does not decide whether a line is met — the Procurement Officer marks that
(SDS P3, Appendix A). When there is no reference the agent says so and the
system never invents one (REQ-21).
"""

from __future__ import annotations

import json

from . import base

PROMPT = "market_research.txt"
VERSION = "1.0"


def run(item: str, specs: str) -> dict:
    user = json.dumps({"item": item, "specification": specs}, indent=2)
    hint = {
        "low": None,
        "high": None,
        "note": "No reference price range could be matched for this item.",
    }
    return base.run("market_research", PROMPT, VERSION, user, offline_hint=hint)
