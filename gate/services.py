"""Gate service (P6/P7): the mandatory adversarial review and the human approval.

One review component and one approval component serve both decisions (SDS 2.3).
The gate fails closed: if the review call cannot produce a usable answer,
approval stays blocked (REQ-36, REQ-37).
"""

from __future__ import annotations

from django.utils import timezone

from accounts.roles import ROLE_APPROVER, ROLE_LOGISTICS
from agents import review_agent
from audit import services as audit_log
from common.model_client import AgentFailed

from .models import Flaw, FlawResponse, Recommendation

AWARD_FLAW_CATEGORIES = [
    "missing_or_stale_evidence", "price_anomaly", "eligibility_doubt",
    "score_rationale_mismatch", "unrealistic_delivery",
]
RECOVERY_FLAW_CATEGORIES = [
    "wrong_tariff_or_free_time", "unmodelled_cost", "ignored_deadline",
    "unsupported_assumption",
]

APPROVING_ROLE = {"award": ROLE_APPROVER, "recovery": ROLE_LOGISTICS}


class GateError(Exception):
    pass


def categories_for(rec_type):
    return AWARD_FLAW_CATEGORIES if rec_type == "award" else RECOVERY_FLAW_CATEGORIES


def run_gate(rec, *, answer_fn=None):
    """Run the adversarial review over at most two rounds (REQ-31 to REQ-38).

    ``answer_fn(flaw, round_no)`` returns ``(choice, text, revised_option)`` for
    the proposing side's response. When it is ``None`` the first open flaw is
    left for a human to answer through the UI.
    """
    rec.gate_status = "Under review"
    rec.save(update_fields=["gate_status"])
    audit_log.log(
        actor_kind="system", action="gate_submitted",
        subject_type="recommendation", subject_id=rec.id,
    )

    for round_no in (1, 2):
        review_input = {
            "option": rec.option,
            "evidence": rec.evidence,
        }
        try:
            out = review_agent.run(review_input, categories_for(rec.type))
        except AgentFailed:
            rec.gate_status = "Review failed"
            rec.save(update_fields=["gate_status"])
            audit_log.log(
                actor_kind="agent", action="gate_failed",
                subject_type="recommendation", subject_id=rec.id,
            )
            return rec  # fail closed

        audit_log.log(
            actor_kind="agent", action="review_result",
            subject_type="recommendation", subject_id=rec.id,
            detail={"round": round_no, "flaw_found": out.get("flaw_found")},
        )

        if not out.get("flaw_found"):
            break

        flaw = Flaw.objects.create(
            recommendation=rec, round=round_no,
            category=out.get("category") or "",
            evidence=out.get("evidence") or "",
            suggested_fix=out.get("suggested_fix") or "",
            severity=out.get("severity") or "Medium",
            status="Open",
        )

        if answer_fn is None:
            return rec  # await the human/proposing-side response

        choice, text, revised_option = answer_fn(flaw, round_no)
        FlawResponse.objects.create(
            flaw=flaw, choice=choice, text=text, revised_option=revised_option,
        )
        if choice == "accept_revise" and revised_option:
            rec.option = revised_option
            rec.save(update_fields=["option"])
            flaw.status = "Addressed"
        elif choice == "rebut":
            evidence = dict(rec.evidence or {})
            evidence.setdefault("rebuttals", []).append({"round": round_no, "text": text})
            rec.evidence = evidence
            rec.save(update_fields=["evidence"])
            flaw.status = "Addressed"
        elif choice == "escalate":
            flaw.status = "Unresolved"

        if round_no == 2:
            flaw.status = "Unresolved"
        flaw.save(update_fields=["status"])

        audit_log.log(
            actor_kind="agent", action="flaw_response",
            subject_type="recommendation", subject_id=rec.id,
            detail={"round": round_no, "choice": choice},
        )

        if choice == "escalate":
            break

    rec.gate_status = "Cleared"
    rec.save(update_fields=["gate_status"])
    audit_log.log(
        actor_kind="system", action="gate_cleared",
        subject_type="recommendation", subject_id=rec.id,
    )
    return rec


def create_recommendation(*, rec_type, option, evidence, tender=None, incident=None):
    return Recommendation.objects.create(
        type=rec_type, option=option, evidence=evidence,
        tender=tender, incident=incident,
    )


def approve(user, rec, decision, reason=""):
    """Shared guards for both decisions (SDS P6/P7)."""
    decision = decision.lower()
    if decision not in ("approve", "reject", "return"):
        raise GateError("Unknown decision.")
    if rec.gate_status != "Cleared":
        raise GateError("Review failed. Approval is blocked until an administrator re-runs the review.")
    if user.role != APPROVING_ROLE[rec.type]:
        raise GateError("Your role cannot approve this recommendation.")
    if rec.type == "award" and rec.tender and rec.tender.created_by_id == user.id:
        raise GateError("The tender's creator cannot approve its award.")
    if decision in ("reject", "return") and not reason.strip():
        raise GateError("A reason is required to reject or return.")

    rec.decision = {"approve": "Approved", "reject": "Rejected", "return": "Returned"}[decision]
    rec.decided_by = user
    rec.decided_at = timezone.now()
    rec.reason = reason
    rec.save(update_fields=["decision", "decided_by", "decided_at", "reason"])

    audit_log.log(
        actor_kind="user", actor=user, action="human_decision",
        subject_type="recommendation", subject_id=rec.id,
        detail={"decision": decision, "reason": reason},
    )
    return rec


def decide_award(user, rec, decision, reason=""):
    approve(user, rec, decision, reason)
    if decision == "approve" and rec.tender:
        rec.tender.status = "Awarded"
        rec.tender.save(update_fields=["status"])
        audit_log.log(
            actor_kind="user", actor=user, action="award_approved",
            subject_type="tender", subject_id=rec.tender.id,
            detail={"recommendation_id": rec.id},
        )
    return rec


def decide_recovery(user, rec, decision, reason=""):
    approve(user, rec, decision, reason)
    if decision == "approve" and rec.incident:
        rec.incident.status = "Resolved"
        rec.incident.cleared_at = timezone.now()
        rec.incident.save(update_fields=["status", "cleared_at"])
    return rec
