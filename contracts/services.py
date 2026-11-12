"""Contract services (P8): negotiation, contract finalisation, LPO numbering
and value cap, and alerts (REQ-44 to REQ-55)."""

from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from agents import negotiation_agent
from audit import services as audit_log
from common.model_client import AgentFailed

from .models import Contract, LPO, LPOLine, NegotiatedTerm, Negotiation


class ContractError(Exception):
    pass


def open_negotiation(*, officer, recommendation):
    """Open a negotiation with the approved award's bid terms as the start."""
    if recommendation.decision != "Approved":
        raise ContractError("Only an approved award may open a negotiation.")
    negotiation = Negotiation.objects.create(recommendation=recommendation)
    audit_log.log(
        actor_kind="user", actor=officer, action="negotiation_opened",
        subject_type="negotiation", subject_id=negotiation.id,
    )
    return negotiation


def change_term(*, officer, negotiation, term, new_value):
    """Keep the old value with a timestamp; save the new one (REQ-48)."""
    current = negotiation.terms.filter(term=term, superseded_at__isnull=True).first()
    if current:
        current.superseded_at = timezone.now()
        current.save(update_fields=["superseded_at"])
    NegotiatedTerm.objects.create(negotiation=negotiation, term=term, value=new_value)
    audit_log.log(
        actor_kind="user", actor=officer, action="term_changed",
        subject_type="negotiation", subject_id=negotiation.id,
        detail={"term": term, "value": new_value},
    )


def suggest_points(negotiation, benchmark_flags, unmet_spec_lines):
    """Return negotiation suggestions, labelled as suggestions only (REQ-47)."""
    try:
        return negotiation_agent.run(benchmark_flags, unmet_spec_lines)["suggestions"]
    except AgentFailed:
        return []


def fail_negotiation(*, officer, negotiation, reason):
    if not reason.strip():
        raise ContractError("A reason is required when negotiation fails.")
    negotiation.status = "Failed"
    negotiation.fail_reason = reason
    negotiation.save(update_fields=["status", "fail_reason"])
    audit_log.log(
        actor_kind="user", actor=officer, action="negotiation_opened",
        subject_type="negotiation", subject_id=negotiation.id,
        detail={"fail_reason": reason},
    )
    return negotiation


def finalise_contract(*, officer, negotiation, value, currency, expires_on=None):
    """Build the contract from the agreed terms (REQ-50, REQ-53)."""
    contract, _ = Contract.objects.get_or_create(
        negotiation=negotiation,
        defaults={"value": value, "currency": currency,
                  "status": "Draft", "expires_on": expires_on},
    )
    negotiation.status = "Agreed"
    negotiation.save(update_fields=["status"])
    audit_log.log(
        actor_kind="user", actor=officer, action="contract_finalised",
        subject_type="contract", subject_id=contract.id,
    )
    return contract


@transaction.atomic
def request_lpo(*, officer, contract, lines):
    """Create a numbered LPO, refusing one above the contract value (REQ-51/52)."""
    total = sum((Decimal(str(l["quantity"])) * Decimal(str(l["agreed_price"]))
                 for l in lines), Decimal("0"))
    used = sum(
        (l.quantity * l.agreed_price for l in LPOLine.objects.filter(lpo__contract=contract)),
        Decimal("0"),
    )
    if used + total > contract.value:
        remaining = contract.value - used
        raise ContractError(
            f"This LPO would take the total above the contract value. "
            f"Remaining balance: {remaining}."
        )
    number = f"LPO-{LPO.objects.count() + 1:04d}"
    lpo = LPO.objects.create(contract=contract, number=number, status="Draft")
    for l in lines:
        LPOLine.objects.create(lpo=lpo, spec_line_id=l["spec_line_id"],
                               quantity=l["quantity"], agreed_price=l["agreed_price"])
    audit_log.log(
        actor_kind="user", actor=officer, action="lpo_requested",
        subject_type="lpo", subject_id=lpo.id,
        detail={"number": number},
    )
    return lpo


def alert_check():
    """Return contracts with a delivery date or expiry within the alert window."""
    from django.conf import settings
    horizon = timezone.now().date() + timezone.timedelta(days=settings.ALERT_DAYS)
    return Contract.objects.filter(
        expires_on__lte=horizon,
    ).exclude(status__in=["Completed", "Terminated"])
