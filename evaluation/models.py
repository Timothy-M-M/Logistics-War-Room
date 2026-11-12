"""Evaluation models (P12): evaluation runs and panel rankings (SDS 5.6)."""

from django.db import models


class EvaluationRun(models.Model):
    LABELS = [("gate_on", "gate_on"), ("gate_off", "gate_off")]

    tender = models.ForeignKey(
        "procurement.Tender", null=True, blank=True, on_delete=models.PROTECT,
        related_name="evaluation_runs",
    )
    incident = models.ForeignKey(
        "recovery.Incident", null=True, blank=True, on_delete=models.PROTECT,
        related_name="evaluation_runs",
    )
    label = models.CharField(max_length=8, choices=LABELS)
    sandbox = models.BooleanField(default=True)
    option_shown = models.JSONField(default=dict, blank=True)
    changed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        subject = f"tender {self.tender_id}" if self.tender_id else f"incident {self.incident_id}"
        return f"{self.label} / {subject}"


class PanelRanking(models.Model):
    VERDICTS = [("Yes", "Yes"), ("Partly", "Partly"), ("No", "No")]

    run = models.ForeignKey(EvaluationRun, on_delete=models.CASCADE, related_name="rankings")
    reviewer_code = models.CharField(max_length=10)
    ranks = models.JSONField(default=list, blank=True)
    flaw_verdict = models.CharField(max_length=6, choices=VERDICTS)
    reason = models.CharField(max_length=400)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.reviewer_code} on run {self.run_id}"
