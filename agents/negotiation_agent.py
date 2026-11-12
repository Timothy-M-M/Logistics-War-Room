"""Negotiation support agent (P8): suggests negotiation points from benchmark
flags and unmet specification lines (REQ-47). Labelled 'suggestions' only.
"""

from __future__ import annotations

import json

from . import base

PROMPT = "negotiation.txt"
VERSION = "1.0"


def run(benchmark_flags: list, unmet_spec_lines: list) -> dict:
    user = json.dumps({
        "benchmark_flags": benchmark_flags,
        "unmet_specification_lines": unmet_spec_lines,
    }, indent=2)
    hint = {"suggestions": ["Clarify the delivery schedule for the flagged line."]}
    return base.run("negotiation", PROMPT, VERSION, user, offline_hint=hint)
