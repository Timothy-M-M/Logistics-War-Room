"""Delivery and inspection models (P9) (SDS 5.6)."""

from django.conf import settings
from django.db import models


class Delivery(models.Model):
    lpo = models.ForeignKey("contracts.LPO", on_delete=models.PROTECT, related_name="deliveries")
    received_on = models.DateField()
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="receipts",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"Delivery #{self.id} for {self.lpo.number}"


class InspectionReport(models.Model):
    RESULTS = [("Accepted", "Accepted"), ("Accepted with defects", "Accepted with defects"),
               ("Rejected", "Rejected")]

    delivery = models.ForeignKey(Delivery, on_delete=models.CASCADE, related_name="inspections")
    lpo_line = models.ForeignKey("contracts.LPOLine", on_delete=models.PROTECT, related_name="inspections")
    quantity_received = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    quantity_accepted = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    condition = models.CharField(max_length=100, blank=True, default="")
    result = models.CharField(max_length=22, choices=RESULTS)
    inspector = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="inspections",
    )
    expert = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="expert_inspections",
    )
    photos = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"Inspection #{self.id} ({self.result})"


class LossIncident(models.Model):
    KINDS = [("lost", "lost"), ("stolen", "stolen"), ("damaged", "damaged")]

    delivery = models.ForeignKey(Delivery, on_delete=models.CASCADE, related_name="loss_incidents")
    kind = models.CharField(max_length=8, choices=KINDS)
    insurance_ref = models.CharField(max_length=40, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Loss #{self.id} ({self.kind})"
