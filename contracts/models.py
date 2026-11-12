"""Contract, negotiation and LPO models (P8) (SDS 5.6)."""

from django.conf import settings
from django.db import models


class Negotiation(models.Model):
    STATUSES = [("Open", "Open"), ("Agreed", "Agreed"), ("Failed", "Failed")]

    recommendation = models.ForeignKey(
        "gate.Recommendation", on_delete=models.PROTECT, related_name="negotiations"
    )
    status = models.CharField(max_length=8, choices=STATUSES, default="Open")
    fail_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Negotiation #{self.id} ({self.status})"


class NegotiatedTerm(models.Model):
    TERMS = [("unit_price", "unit_price"), ("delivery_schedule", "delivery_schedule"),
             ("payment_terms", "payment_terms"), ("transport", "transport"),
             ("insurance_holder", "insurance_holder"), ("insurance_amount", "insurance_amount"),
             ("insurance_events", "insurance_events")]

    negotiation = models.ForeignKey(Negotiation, on_delete=models.CASCADE, related_name="terms")
    term = models.CharField(max_length=24, choices=TERMS)
    value = models.TextField()
    superseded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.term} = {self.value}"


class Contract(models.Model):
    STATUSES = [("Draft", "Draft"), ("Active", "Active"), ("Part-delivered", "Part-delivered"),
                ("Completed", "Completed"), ("Terminated", "Terminated")]
    CURRENCIES = [("KES", "KES"), ("USD", "USD")]

    negotiation = models.OneToOneField(Negotiation, on_delete=models.PROTECT, related_name="contract")
    value = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, choices=CURRENCIES)
    status = models.CharField(max_length=14, choices=STATUSES, default="Draft")
    expires_on = models.DateField(null=True, blank=True)
    version = models.IntegerField(default=1)

    def __str__(self):
        return f"Contract #{self.id} ({self.status})"


class LPO(models.Model):
    STATUSES = [("Draft", "Draft"), ("Approved", "Approved"), ("Issued", "Issued")]

    contract = models.ForeignKey(Contract, on_delete=models.PROTECT, related_name="lpos")
    number = models.CharField(max_length=20, unique=True)
    status = models.CharField(max_length=8, choices=STATUSES, default="Draft")
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="approved_lpos",
    )
    pdf = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return self.number


class LPOLine(models.Model):
    lpo = models.ForeignKey(LPO, on_delete=models.CASCADE, related_name="lines")
    spec_line = models.ForeignKey("procurement.SpecLine", on_delete=models.PROTECT, related_name="lpo_lines")
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    agreed_price = models.DecimalField(max_digits=14, decimal_places=2)

    def __str__(self):
        return f"{self.lpo.number} / {self.spec_line.item}"
