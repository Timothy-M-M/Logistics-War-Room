"""Delivery services (P9): receipt, inspection and loss incidents (REQ-71 to REQ-76)."""

from __future__ import annotations

from decimal import Decimal

from django.db.models import Sum

from audit import services as audit_log

from .models import Delivery, InspectionReport, LossIncident


class DeliveryError(Exception):
    pass


def receive(*, officer, lpo, lines):
    """Record quantities and condition against the LPO, keeping the balance open."""
    delivery = Delivery.objects.create(lpo=lpo, received_on=__import__("django.utils.timezone", fromlist=["now"]).now().date(), received_by=officer)
    for line in lines:
        lpo_line = lpo.lines.get(pk=line["lpo_line_id"])
        already = lpo_line.inspections.aggregate(total=Sum("quantity_received"))["total"] or Decimal("0")
        received = Decimal(str(line["quantity_received"]))
        if received > (lpo_line.quantity - already):
            raise DeliveryError("Received quantity cannot exceed the quantity ordered.")
        InspectionReport.objects.create(
            delivery=delivery, lpo_line=lpo_line,
            quantity_received=received, quantity_accepted=0,
            condition=line.get("condition", ""), result="Accepted",
            inspector=officer,
        )
    audit_log.log(
        actor_kind="user", actor=officer, action="goods_received",
        subject_type="lpo", subject_id=lpo.id,
    )
    return delivery


def inspect(*, inspector, delivery, results):
    """Record the inspection result per line against the specification."""
    for result in results:
        line = delivery.inspections.get(pk=result["inspection_id"])
        line.result = result["result"]
        line.quantity_accepted = Decimal(str(result.get("quantity_accepted", 0) or 0))
        line.condition = result.get("condition", line.condition)
        line.inspector = inspector
        line.save(update_fields=["result", "quantity_accepted", "condition", "inspector"])
    audit_log.log(
        actor_kind="user", actor=inspector, action="inspection_done",
        subject_type="delivery", subject_id=delivery.id,
    )
    return delivery


def record_loss(*, officer, delivery, kind, insurance_ref="", notes=""):
    loss = LossIncident.objects.create(
        delivery=delivery, kind=kind, insurance_ref=insurance_ref, notes=notes,
    )
    audit_log.log(
        actor_kind="user", actor=officer, action="loss_recorded",
        subject_type="delivery", subject_id=delivery.id,
        detail={"kind": kind},
    )
    return loss
