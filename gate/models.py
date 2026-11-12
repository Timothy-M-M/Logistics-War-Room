"""Gate models (P6/P7): Recommendation, Flaw and FlawResponse (SDS 5.6).

One Recommendation record serves both decisions (award and recovery); exactly
one of ``tender`` / ``incident`` is set.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q


class Recommendation(models.Model):
    TYPES = [("award", "award"), ("recovery", "recovery")]
    GATE_STATUSES = [("Not submitted", "Not submitted"), ("Under review", "Under review"),
                     ("Cleared", "Cleared"), ("Review failed", "Review failed")]
    DECISIONS = [("Pending", "Pending"), ("Approved", "Approved"),
                 ("Rejected", "Rejected"), ("Returned", "Returned")]

    type = models.CharField(max_length=10, choices=TYPES)
    option = models.JSONField(default=dict, blank=True)
    evidence = models.JSONField(default=dict, blank=True)
    gate_status = models.CharField(max_length=14, choices=GATE_STATUSES, default="Not submitted")
    version = models.IntegerField(default=1)
    decision = models.CharField(max_length=10, choices=DECISIONS, default="Pending")
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="decisions",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    reason = models.TextField(blank=True, default="")
    tender = models.ForeignKey(
        "procurement.Tender", null=True, blank=True, on_delete=models.PROTECT,
        related_name="recommendations",
    )
    incident = models.ForeignKey(
        "recovery.Incident", null=True, blank=True, on_delete=models.PROTECT,
        related_name="recommendations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(
                condition=(Q(tender__isnull=False) & Q(incident__isnull=True))
                | (Q(tender__isnull=True) & Q(incident__isnull=False)),
                name="recommendation_exactly_one_parent",
            ),
        ]
        indexes = [
            models.Index(fields=["type", "gate_status"]),
        ]

    def option_shown(self):
        """What the person would have been shown (used by the evaluation runner).

        The gate status is deliberately excluded: the evaluation's "changed"
        flag must reflect whether the review actually altered the option or its
        evidence (a found flaw that was rebutted or revised), not merely that
        the gate ran.
        """
        return {
            "option": self.option,
            "evidence": self.evidence,
            "flaws": [
                {"category": f.category, "severity": f.severity, "status": f.status}
                for f in self.flaws.all()
            ],
        }

    def __str__(self):
        return f"{self.type} rec #{self.id} ({self.gate_status})"


class Flaw(models.Model):
    SEVERITIES = [("Low", "Low"), ("Medium", "Medium"), ("High", "High")]
    STATUSES = [("Open", "Open"), ("Addressed", "Addressed"), ("Unresolved", "Unresolved")]

    recommendation = models.ForeignKey(Recommendation, on_delete=models.CASCADE, related_name="flaws")
    round = models.PositiveSmallIntegerField(default=1)
    category = models.CharField(max_length=40)
    evidence = models.TextField(blank=True, default="")
    suggested_fix = models.TextField(blank=True, default="")
    severity = models.CharField(max_length=6, choices=SEVERITIES, default="Medium")
    status = models.CharField(max_length=12, choices=STATUSES, default="Open")

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["recommendation", "round"]),
        ]

    def __str__(self):
        return f"Flaw #{self.id} ({self.category})"


class FlawResponse(models.Model):
    CHOICES = [("accept_revise", "accept_revise"), ("rebut", "rebut"), ("escalate", "escalate")]

    flaw = models.OneToOneField(Flaw, on_delete=models.CASCADE, related_name="response")
    choice = models.CharField(max_length=14, choices=CHOICES)
    text = models.TextField(blank=True, default="")
    revised_option = models.JSONField(null=True, blank=True)

    def __str__(self):
        return f"Response to flaw #{self.flaw_id} ({self.choice})"
