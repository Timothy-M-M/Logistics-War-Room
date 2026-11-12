"""Shipping and recovery models (P4/P5): shipments, containers, incidents,
tariffs and exposure calculations (SDS 5.6)."""

from django.db import models


class Shipment(models.Model):
    lpo = models.ForeignKey("contracts.LPO", on_delete=models.PROTECT, related_name="shipments")
    vessel = models.CharField(max_length=100)
    voyage = models.CharField(max_length=30)
    carrier = models.CharField(max_length=60)
    original_eta = models.DateTimeField()
    current_eta = models.DateTimeField()
    free_time_days = models.IntegerField(default=0)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.vessel} {self.voyage}"


class Container(models.Model):
    SIZES = [("20", "20"), ("40", "40"), ("40HC", "40HC")]
    TYPES = [("dry", "dry"), ("reefer", "reefer")]

    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="containers")
    number = models.CharField(max_length=11)
    size = models.CharField(max_length=4, choices=SIZES)
    type = models.CharField(max_length=10, choices=TYPES)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.number


class Incident(models.Model):
    TRIGGERS = [("eta_slip", "eta_slip"), ("anchor_wait", "anchor_wait")]
    STATUSES = [("Open", "Open"), ("Resolved", "Resolved"), ("No options", "No options")]

    trigger = models.CharField(max_length=12, choices=TRIGGERS)
    status = models.CharField(max_length=10, choices=STATUSES, default="Open")
    raised_at = models.DateTimeField(auto_now_add=True)
    cleared_at = models.DateTimeField(null=True, blank=True)
    # Trigger specifics (vessel, voyage, slip hours, anchor hours) kept here so
    # the recovery pipeline can price exposure without a model reading the log.
    detail = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["status", "trigger"]),
        ]

    def __str__(self):
        return f"Incident #{self.id} ({self.trigger})"


class IncidentShipment(models.Model):
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="incident_shipments")
    shipment = models.ForeignKey(Shipment, on_delete=models.PROTECT, related_name="incidents")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["incident", "shipment"], name="uniq_incident_shipment"),
        ]

    def __str__(self):
        return f"{self.incident_id} -> shipment {self.shipment_id}"


class Tariff(models.Model):
    carrier = models.CharField(max_length=60)
    version = models.CharField(max_length=20)
    captured_on = models.DateField()
    source = models.CharField(max_length=200)

    class Meta:
        ordering = ["carrier", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["carrier", "version"], name="uniq_tariff_version"),
        ]

    def __str__(self):
        return f"{self.carrier} v{self.version}"


class TariffLine(models.Model):
    KINDS = [("demurrage", "demurrage"), ("detention", "detention")]

    tariff = models.ForeignKey(Tariff, on_delete=models.CASCADE, related_name="lines")
    container_size = models.CharField(max_length=4)
    container_type = models.CharField(max_length=10)
    kind = models.CharField(max_length=10, choices=KINDS)
    free_days = models.IntegerField(default=0)
    from_day = models.IntegerField()
    to_day = models.IntegerField()
    daily_rate = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.tariff.carrier} {self.container_size} {self.container_type} {self.kind}"


class ExposureCalc(models.Model):
    OPTION_KINDS = [("reroute", "reroute"), ("expedite", "expedite"),
                    ("hold", "hold"), ("absorb", "absorb")]

    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, related_name="exposure_calcs")
    container = models.ForeignKey(Container, on_delete=models.PROTECT, related_name="exposure_calcs")
    tariff_line = models.ForeignKey(TariffLine, null=True, blank=True, on_delete=models.PROTECT, related_name="exposure_calcs")
    option_kind = models.CharField(max_length=10, choices=OPTION_KINDS)
    days_beyond = models.IntegerField(default=0)
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    priced = models.BooleanField(default=True)
    steps = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.option_kind} / container {self.container_id}"
