"""Invoice and payment models (P10) (SDS 5.6)."""

from django.conf import settings
from django.db import models


class Invoice(models.Model):
    MATCH_RESULTS = [("Matched", "Matched"), ("Flagged", "Flagged")]
    STATUSES = [("Captured", "Captured"), ("Matched", "Matched"), ("Paid", "Paid")]

    lpo = models.ForeignKey("contracts.LPO", on_delete=models.PROTECT, related_name="invoices")
    supplier = models.ForeignKey("procurement.Supplier", on_delete=models.PROTECT, related_name="invoices")
    number = models.CharField(max_length=40)
    date = models.DateField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    tax = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    match_result = models.CharField(max_length=8, choices=MATCH_RESULTS, default="Captured")
    flags = models.JSONField(default=list, blank=True)
    payable_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    status = models.CharField(max_length=8, choices=STATUSES, default="Captured")

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(fields=["supplier", "number"], name="uniq_invoice_number"),
        ]

    def __str__(self):
        return f"Invoice {self.number}"


class PaymentVoucher(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="vouchers")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    prepared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="prepared_vouchers",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="approved_vouchers",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Voucher for {self.invoice.number}"


class Payment(models.Model):
    voucher = models.ForeignKey(PaymentVoucher, on_delete=models.PROTECT, related_name="payments")
    reference = models.CharField(max_length=40)
    method = models.CharField(max_length=20)
    paid_on = models.DateField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)

    def __str__(self):
        return f"Payment {self.reference}"
