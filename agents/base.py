"""Shared agent machinery (SDS 3.3: one path for every model call).

Every agent builds its prompt from a versioned prompt file, calls the model
client, and validates the returned JSON against that role's schema. A reply
that fails the schema check counts as a failed call.
"""

from __future__ import annotations

from pathlib import Path

from django.conf import settings

from common import model_client, schema_check

AGENT_VERSION = "1.0.0"


def load_prompt(name: str) -> str:
    path: Path = settings.PROMPT_DIR / name
    return path.read_text(encoding="utf-8")


def run(role: str, prompt_name: str, prompt_version: str, user_content: str,
        offline_hint: dict | None = None) -> dict:
    """Run one agent call through the common path and return validated JSON.

    Raises :class:`common.model_client.AgentFailed` when the call fails or the
    reply does not match the role schema.
    """
    system = load_prompt(prompt_name)
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_content},
    ]
    output = model_client.complete(
        role, prompt_version, messages, offline_hint=offline_hint,
    )
    ok, errors = schema_check.validate(role, output)
    if not ok:
        raise model_client.AgentFailed(
            f"{role} output failed schema check: {', '.join(errors)}"
        )
    return output
