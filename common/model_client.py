"""Model client (SDS 3.2/3.3).

One place sends every language-model call. It records the model name, prompt
version and settings for every call in an ``AgentCall`` row (REQ-83), keeps long
calls off the page, and falls back to a clearly-labelled offline mode when no
API key is configured so the system remains demonstrable end to end without an
external service.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from django.conf import settings


class AgentFailed(Exception):
    """Raised when a model call cannot produce a usable reply."""


def _extract_json(text: str):
    """Return a parsed object from raw assistant text, tolerating code fences."""
    if not text:
        return None
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1] if text.count("```") >= 2 else text
        text = text.strip()
        if text.startswith("json"):
            text = text[4:].strip()
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None


def _post_chat(messages, temperature, response_format) -> str:
    payload = {
        "model": settings.MODEL_NAME,
        "messages": messages,
        "temperature": temperature,
    }
    if response_format == "json":
        payload["response_format"] = {"type": "json_object"}

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        settings.MODEL_BASE_URL.rstrip("/") + "/chat/completions",
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.MODEL_API_KEY}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=settings.MODEL_TIMEOUT_SECONDS) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return body["choices"][0]["message"]["content"]


def complete(role, prompt_version, messages, *, temperature=0.0,
             response_format="json", offline_hint=None):
    """Run one model call, record it, and return the parsed JSON object.

    ``role`` and ``prompt_version`` are recorded verbatim for the audit trail.
    ``offline_hint`` is the deterministic stand-in returned when no API key is
    set (model recorded as ``"offline"`` so provenance is never confused).
    Raises :class:`AgentFailed` when the call cannot succeed.
    """
    from audit.models import AgentCall  # local import avoids app-load cycles

    started = time.monotonic()
    ok = False
    output = None
    error = None
    model = settings.MODEL_NAME

    if settings.MODEL_API_KEY:
        try:
            output = _extract_json(_post_chat(messages, temperature, response_format))
            ok = output is not None
            if not ok:
                error = "reply was not valid JSON"
        except (urllib.error.URLError, urllib.error.HTTPError, OSError, KeyError, ValueError) as exc:
            error = f"{type(exc).__name__}: {exc}"
    else:
        model = "offline"
        output = offline_hint or {}
        ok = True

    duration_ms = int((time.monotonic() - started) * 1000)

    AgentCall.objects.create(
        role=role,
        model=model,
        prompt_version=prompt_version,
        settings={"temperature": temperature, "response_format": response_format},
        input={"messages": messages},
        output=output or {},
        ok=ok,
        attempt=1,
        duration_ms=duration_ms,
        error=error or "",
    )

    if not ok or output is None:
        raise AgentFailed(f"model call for {role} failed: {error or 'no output'}")

    return output
