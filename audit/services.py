"""The logging module (P11): the *only* code that writes the decision log.

Every other module calls these functions; nothing else touches DecisionLogEntry
(REQ-84, REQ-85). Entries are hash-chained inside a single transaction so two
writers cannot extend the same entry.
"""

from __future__ import annotations

import hashlib
import json

from django.db import transaction
from django.utils import timezone

from .models import AgentCall, DecisionLogEntry

GENESIS = "0" * 64


def _canonical(payload: dict) -> str:
    """Deterministic serialisation used for the hash (sort_keys removes any
    ordering dependence on JSON object keys)."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _payload(entry: DecisionLogEntry) -> dict:
    return {
        "actor_kind": entry.actor_kind,
        "actor": entry.actor_id,
        "agent_version": entry.agent_version,
        "model": entry.model,
        "prompt_version": entry.prompt_version,
        "action": entry.action,
        "subject_type": entry.subject_type,
        "subject_id": entry.subject_id,
        "detail": entry.detail,
        "time": entry.created_at.isoformat(),
    }


@transaction.atomic
def log(*, actor_kind, action, actor=None, agent_version="", model="",
        prompt_version="", subject_type="", subject_id=None, detail=None,
        input_ref=None, output_ref=None) -> DecisionLogEntry:
    """Append one entry. Returns the created entry."""
    detail = dict(detail or {})
    if input_ref is not None:
        detail["input_ref"] = input_ref
    if output_ref is not None:
        detail["output_ref"] = output_ref

    last = DecisionLogEntry.objects.order_by("-id").first()
    prev_hash = last.hash if last else GENESIS
    now = timezone.now()

    payload = {
        "actor_kind": actor_kind,
        "actor": actor.pk if actor is not None else None,
        "agent_version": agent_version,
        "model": model,
        "prompt_version": prompt_version,
        "action": action,
        "subject_type": subject_type,
        "subject_id": subject_id,
        "detail": detail,
        "time": now.isoformat(),
    }
    digest = hashlib.sha256((prev_hash + _canonical(payload)).encode("utf-8")).hexdigest()

    return DecisionLogEntry.objects.create(
        actor_kind=actor_kind,
        actor=actor,
        agent_version=agent_version,
        model=model,
        prompt_version=prompt_version,
        action=action,
        subject_type=subject_type,
        subject_id=subject_id,
        detail=detail,
        prev_hash=prev_hash,
        hash=digest,
        created_at=now,
    )


def log_agent(role, action, *, call_id=None, subject_type="", subject_id=None,
              agent_version="", model="", prompt_version="", detail=None):
    """Convenience wrapper for agent actions, referencing an AgentCall row."""
    return log(
        actor_kind="agent",
        action=action,
        agent_version=agent_version,
        model=model,
        prompt_version=prompt_version,
        subject_type=subject_type,
        subject_id=subject_id,
        detail=detail,
        input_ref=call_id,
        output_ref=call_id,
    )


def integrity_check():
    """Walk the chain and return ('intact', None) or ('broken at entry', id)."""
    prev = GENESIS
    for entry in DecisionLogEntry.objects.order_by("id"):
        if entry.prev_hash != prev:
            return "broken at entry", entry.id
        expected = hashlib.sha256((prev + _canonical(_payload(entry))).encode("utf-8")).hexdigest()
        if entry.hash != expected:
            return "broken at entry", entry.id
        prev = entry.hash
    return "intact", None


def trail(subject_type, subject_id):
    """The full trail for one tender or incident, in time order (REQ-86)."""
    return DecisionLogEntry.objects.filter(
        subject_type=subject_type, subject_id=subject_id
    ).order_by("id")


def recent(limit=100):
    return DecisionLogEntry.objects.order_by("-id")[:limit]


def link_agent_call(call_id, entry):
    """Point an AgentCall row back at the log entry that references it."""
    AgentCall.objects.filter(id=call_id).update(log_entry=entry)
