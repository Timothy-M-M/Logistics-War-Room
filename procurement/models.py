"""Procurement models (P2): tenders, specification lines, criteria, suppliers,
supplier documents, compliance checks, bids and bid lines (SDS 5.6)."""

from django.conf import settings
from django.db import models


class Tender(models.Model):
    STATUSES = [("Draft", "Draft"), ("Published", "Published"),
                ("Closed", "Closed"), ("Awarded", "Awarded")]
    CURRENCIES = [("KES", "KES"), ("USD", "USD")]

    reference = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=200)
    issuer = models.CharField(max_length=200)
    budget_ceiling = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, choices=CURRENCIES)
    destination = models.CharField(max_length=200, blank=True, default="")
    delivery_terms = models.CharField(max_length=200, blank=True, default="")
    closing_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=STATUSES, default="Draft")
    version = models.IntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="tenders_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.reference} — {self.title}"


class SpecLine(models.Model):
    tender = models.ForeignKey(Tender, on_delete=models.PROTECT, related_name="spec_lines")
    item = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit = models.CharField(max_length=20)
    technical_spec = models.TextField(blank=True, default="")
    required_date = models.DateField()

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.item


class Criterion(models.Model):
    KINDS = [("technical", "technical"), ("benchmark", "benchmark"),
             ("price", "price"), ("delivery", "delivery")]

    tender = models.ForeignKey(Tender, on_delete=models.PROTECT, related_name="criteria")
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=10, choices=KINDS)
    weight = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.name} ({self.kind})"


class Supplier(models.Model):
    name = models.CharField(max_length=200)
    registration_no = models.CharField(max_length=40, blank=True, default="")
    tax_pin = models.CharField(max_length=20, blank=True, default="")
    contact = models.CharField(max_length=100, blank=True, default="")
    email = models.CharField(max_length=254, blank=True, default="")
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="supplier_profile",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class SupplierDocument(models.Model):
    KINDS = [("incorporation", "incorporation"), ("tax_certificate", "tax_certificate"),
             ("audited_accounts", "audited_accounts"), ("previous_projects", "previous_projects")]
    TYPES = [("PDF", "PDF"), ("JPG", "JPG"), ("PNG", "PNG")]

    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=20, choices=KINDS)
    file = models.CharField(max_length=255)
    size_bytes = models.IntegerField(default=0)
    content_type = models.CharField(max_length=10, choices=TYPES)
    sha256 = models.CharField(max_length=64)
    expires_on = models.DateField(null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.supplier.name} / {self.kind}"


class ComplianceCheck(models.Model):
    CHECK_TYPES = [("registered_company", "registered_company"),
                   ("tax_compliance", "tax_compliance"),
                   ("audited_statements", "audited_statements"),
                   ("previous_projects", "previous_projects")]
    RESULTS = [("Pass", "Pass"), ("Fail", "Fail"), ("Needs human check", "Needs human check")]

    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="checks")
    tender = models.ForeignKey(Tender, on_delete=models.CASCADE, related_name="checks")
    check_type = models.CharField(max_length=20, choices=CHECK_TYPES)
    result = models.CharField(max_length=20, choices=RESULTS, blank=True, default="")
    passage = models.TextField(blank=True, default="")
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="confirmed_checks",
    )
    override_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["supplier", "tender", "check_type"], name="uniq_compliance_check"
            ),
        ]

    def __str__(self):
        return f"{self.supplier.name} / {self.check_type}: {self.result}"


class Bid(models.Model):
    tender = models.ForeignKey(Tender, on_delete=models.CASCADE, related_name="bids")
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, related_name="bids")
    submitted_at = models.DateTimeField(auto_now_add=True)
    lead_days = models.IntegerField(default=0)
    transport = models.TextField(blank=True, default="")
    insurance = models.TextField(blank=True, default="")
    total_price = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tender", "supplier"], name="uniq_bid_per_supplier"),
        ]

    def __str__(self):
        return f"{self.supplier.name} → {self.tender.reference}"


class BidLine(models.Model):
    PRICE_FLAGS = [("none", "none"), ("unusually high", "unusually high"),
                   ("unusually low", "unusually low"), ("no reference", "no reference")]

    bid = models.ForeignKey(Bid, on_delete=models.CASCADE, related_name="lines")
    spec_line = models.ForeignKey(SpecLine, on_delete=models.PROTECT, related_name="bid_lines")
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    marked_met = models.BooleanField(default=False)
    price_flag = models.CharField(max_length=20, choices=PRICE_FLAGS, default="none")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.bid_id} / {self.spec_line.item}"
