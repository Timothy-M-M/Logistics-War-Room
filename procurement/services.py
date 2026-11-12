"""Procurement services (P2): tender set-up and publication, bids, and the four
eligibility checks (REQ-7 to REQ-19)."""

from __future__ import annotations

from datetime import date

from django.utils import timezone

from agents import compliance_agent
from audit import services as audit_log
from common.model_client import AgentFailed

from .models import Bid, ComplianceCheck, Supplier, SupplierDocument, Tender

MANDATORY_CHECKS = ["registered_company", "tax_compliance", "audited_statements", "previous_projects"]

# The four eligibility checks are named differently from the supplier documents
# they read (SDS 5.6): a check reads its matching document kind.
CHECK_DOCUMENT_KIND = {
    "registered_company": "incorporation",
    "tax_compliance": "tax_certificate",
    "audited_statements": "audited_accounts",
    "previous_projects": "previous_projects",
}


class ValidationError(Exception):
    pass


def create_tender(*, created_by, reference, title, issuer, budget_ceiling,
                  currency, destination, delivery_terms, closing_at, spec_lines,
                  criteria):
    """Validate and save a Draft tender (REQ-9, REQ-12)."""
    if closing_at <= timezone.now():
        raise ValidationError("Closing time must be in the future.")
    if budget_ceiling <= 0:
        raise ValidationError("Budget ceiling must be greater than zero.")
    for line in spec_lines:
        if float(line.get("quantity", 0)) <= 0:
            raise ValidationError("Every specification line needs a quantity above zero.")
    total_weight = sum(float(c.get("weight", 0)) for c in criteria)
    if abs(total_weight - 100.0) > 0.001:
        raise ValidationError(f"Weights total {total_weight}%. They must total 100%.")

    tender = Tender.objects.create(
        reference=reference, title=title, issuer=issuer,
        budget_ceiling=budget_ceiling, currency=currency,
        destination=destination, delivery_terms=delivery_terms,
        closing_at=closing_at, status="Draft", created_by=created_by,
    )
    for line in spec_lines:
        tender.spec_lines.create(**line)
    for crit in criteria:
        tender.criteria.create(**crit)

    audit_log.log(
        actor_kind="user", actor=created_by, action="tender_created",
        subject_type="tender", subject_id=tender.id,
    )
    return tender


def publish_tender(tender, *, actor):
    """Lock the specification and criteria and publish (REQ-11)."""
    if actor.role != "Procurement Officer":
        raise ValidationError("Only a Procurement Officer may publish a tender.")
    tender.status = "Published"
    tender.save(update_fields=["status"])
    audit_log.log(
        actor_kind="user", actor=actor, action="tender_published",
        subject_type="tender", subject_id=tender.id,
    )
    return tender


def submit_bid(*, tender, supplier, lead_days, transport, insurance, lines):
    """Save one bid per supplier, rejecting bids after the closing time (REQ-16)."""
    if timezone.now() > tender.closing_at:
        raise ValidationError("This tender has closed. Bids are no longer accepted.")
    if Bid.objects.filter(tender=tender, supplier=supplier).exists():
        raise ValidationError("This supplier already has a bid on this tender.")

    total = sum(float(line.get("unit_price", 0)) for line in lines)
    bid = Bid.objects.create(
        tender=tender, supplier=supplier, lead_days=lead_days,
        transport=transport, insurance=insurance, total_price=total,
    )
    for line in lines:
        bid.lines.create(spec_line_id=line["spec_line_id"],
                         unit_price=line["unit_price"])
    audit_log.log(
        actor_kind="user", actor=supplier.user, action="bid_submitted",
        subject_type="tender", subject_id=tender.id,
        detail={"bid_id": bid.id},
    )
    return bid


def vet_supplier(*, supplier, tender):
    """Run the compliance agent over the four checks and save each result.

    A missing document fails; a failed call becomes "Needs human check"; the
    tax-certificate expiry is compared with today's date in code (SDS P2).
    """
    results = []
    for check_type in MANDATORY_CHECKS:
        doc_kind = CHECK_DOCUMENT_KIND[check_type]
        docs = SupplierDocument.objects.filter(supplier=supplier, kind=doc_kind)
        if not docs.exists():
            result, passage = "Fail", "missing document"
            expiry = None
        else:
            summaries = {check_type: docs.first().file}
            try:
                out = compliance_agent.run(summaries)
                result, passage = out["result"], out.get("passage", "")
                expiry = out.get("expiry_date")
            except AgentFailed:
                result, passage, expiry = "Needs human check", "compliance call failed", None

        if check_type == "tax_compliance" and expiry:
            try:
                expiry_date = date.fromisoformat(str(expiry)[:10])
                if expiry_date < date.today():
                    result, passage = "Fail", "expired tax certificate"
            except ValueError:
                pass

        check, _ = ComplianceCheck.objects.update_or_create(
            supplier=supplier, tender=tender, check_type=check_type,
            defaults={"result": result, "passage": passage},
        )
        results.append(check)

    audit_log.log(
        actor_kind="system", action="vetting_done",
        subject_type="supplier", subject_id=supplier.id,
        detail={"tender_id": tender.id, "results": [r.result for r in results]},
    )
    return results


def confirm_check(*, check, actor, decision, reason=""):
    """A person confirms or overrides a check; an override needs a reason (REQ-18)."""
    if decision == "override" and not reason.strip():
        raise ValidationError("A reason is required to override this result.")
    check.confirmed_by = actor
    if decision == "override":
        check.override_reason = reason
    check.save(update_fields=["confirmed_by", "override_reason"])
    action = "compliance_override" if decision == "override" else "compliance_confirmed"
    audit_log.log(
        actor_kind="user", actor=actor, action=action,
        subject_type="supplier", subject_id=check.supplier_id,
        detail={"check_id": check.id, "reason": reason},
    )
    return check


def eligible_bids(tender):
    """Bids whose supplier has no failed mandatory check (or a recorded override)."""
    eligible = []
    for bid in tender.bids.select_related("supplier").all():
        checks = {c.check_type: c for c in bid.supplier.checks.filter(tender=tender)}
        blocked = any(
            c.result == "Fail" and not c.override_reason
            for c in checks.values()
        )
        if not blocked:
            eligible.append(bid)
    return eligible
