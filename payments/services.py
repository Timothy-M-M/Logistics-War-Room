"""Payment services (P10): invoice capture, three-way match, voucher and payment
(REQ-77 to REQ-82). Nothing is sent to a bank (REQ-82)."""

from __future__ import annotations

from decimal import Decimal

from django.utils import timezone

from audit import services as audit_log

from .models import Invoice, Payment, PaymentVoucher


class PaymentError(Exception):
    pass


def capture_invoice(*, finance, lpo, supplier, number, date, amount, tax=0):
    """Capture an invoice, rejecting a duplicate number for the supplier (REQ-78)."""
    if Invoice.objects.filter(supplier=supplier, number=number).exists():
        raise PaymentError("This supplier already has an invoice with that number.")
    invoice = Invoice.objects.create(
        lpo=lpo, supplier=supplier, number=number, date=date,
        amount=amount, tax=tax,
    )
    audit_log.log(
        actor_kind="user", actor=finance, action="invoice_captured",
        subject_type="invoice", subject_id=invoice.id,
        detail={"number": number},
    )
    return invoice


def three_way_match(invoice):
    """Check the invoice against the LPO and the acceptance record (REQ-79)."""
    lpo = invoice.lpo
    flags = []
    payable = Decimal("0")
    for lpo_line in lpo.lines.all():
        accepted = Decimal("0")
        has_acceptance = False
        rejected = False
        for inspection in lpo_line.inspections.all():
            has_acceptance = True
            if inspection.result == "Rejected":
                rejected = True
            else:
                accepted += inspection.quantity_accepted
        if not has_acceptance:
            flags.append("missing acceptance")
            continue
        if rejected:
            flags.append("rejected goods")
            continue
        payable += accepted * lpo_line.agreed_price

    lpo_total = sum((l.quantity * l.agreed_price for l in lpo.lines.all()), Decimal("0"))
    if invoice.amount != lpo_total:
        flags.append("price mismatch")
    if payable != invoice.amount:
        flags.append("quantity mismatch")

    invoice.flags = flags
    invoice.payable_total = payable
    invoice.match_result = "Matched" if not flags else "Flagged"
    invoice.status = "Matched"
    invoice.save(update_fields=["flags", "payable_total", "match_result", "status"])

    audit_log.log(
        actor_kind="system", action="match_run",
        subject_type="invoice", subject_id=invoice.id,
        detail={"flags": flags, "payable_total": str(payable)},
    )
    return invoice


def prepare_voucher(*, finance, invoice, amount):
    """Prepare a voucher; the amount cannot exceed the payable value (REQ-80)."""
    amount = Decimal(str(amount))
    if amount > invoice.payable_total:
        raise PaymentError("A voucher above the accepted value is refused.")
    voucher = PaymentVoucher.objects.create(
        invoice=invoice, amount=amount, prepared_by=finance,
    )
    audit_log.log(
        actor_kind="user", actor=finance, action="voucher_prepared",
        subject_type="invoice", subject_id=invoice.id,
        detail={"amount": str(amount)},
    )
    return voucher


def approve_voucher(*, approver, voucher, reference, method):
    """Record the payment; the preparer cannot be the approver (REQ-81)."""
    if voucher.prepared_by_id == approver.id:
        raise PaymentError("A different user must approve this.")
    payment = Payment.objects.create(
        voucher=voucher, reference=reference, method=method,
        paid_on=timezone.now().date(), amount=voucher.amount,
    )
    voucher.approved_by = approver
    voucher.save(update_fields=["approved_by"])
    voucher.invoice.status = "Paid"
    voucher.invoice.save(update_fields=["status"])
    audit_log.log(
        actor_kind="user", actor=approver, action="payment_recorded",
        subject_type="invoice", subject_id=voucher.invoice_id,
        detail={"reference": reference, "method": method},
    )
    return payment
