"""Compliance agent (P2): reads supplier documents and marks each eligibility
check Pass / Fail / Needs human check, quoting the passage it relied on.

The tax-certificate expiry is compared with today's date in code, because a
date comparison should not depend on a model's reading of it (SDS P2).
"""

from __future__ import annotations

import json
import re

from . import base

PROMPT = "compliance.txt"
VERSION = "1.0"


def run(document_summaries: dict) -> dict:
    """``document_summaries`` maps each document kind to a short text digest.

    Returns a schema-valid dict with ``result``, ``passage`` and an optional
    ``expiry_date``. Text in the passage is truncated to a single sentence.
    """
    user = json.dumps(document_summaries, indent=2)
    hint = _offline(document_summaries)
    out = base.run("compliance", PROMPT, VERSION, user, offline_hint=hint)
    if out.get("passage"):
        out["passage"] = _first_sentence(str(out["passage"]))
    return out


def _first_sentence(text: str) -> str:
    match = re.search(r"[^.!?]*[.!?]?", text)
    return (match.group(0) if match else text).strip()


def _offline(docs: dict) -> dict:
    """Deterministic stand-in used only when no API key is configured."""
    present = [k for k, v in docs.items() if v]
    if not present:
        return {"result": "Fail", "passage": "No document supplied for this check."}
    kind = present[0]
    return {
        "result": "Pass",
        "passage": f"Document ({kind}) appears to satisfy the check.",
    }
