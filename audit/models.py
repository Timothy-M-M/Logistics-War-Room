"""The decision log (P11) and AgentCall models (SDS 5.1 / 5.6).

DecisionLogEntry is append-only and hash-chained: each entry holds the previous
entry's hash, so a changed or removed entry is found by the integrity check
(REQ-84, REQ-85). AgentCall stores the prompt version, case data and JSON that
the log's input/output references point to (SDS 5.1).
"""

from django.conf import settings
from django.db import models


class AgentCall(models.Model):
    """One language-model call, kept exactly as sent and as received (REQ-83)."""

    role = models.CharField(max_length=20)
    model = models.CharField(max_length=60)
    prompt_version = models.CharField(max_length=20)
    settings = models.JSONField(default=dict, blank=True)
    input = models.JSONField(default=dict, blank=True)
    output = models.JSONField(default=dict, blank=True)
    ok = models.BooleanField(default=False)
    attempt = models.PositiveSmallIntegerField(default=1)
    duration_ms = models.IntegerField(default=0)
    error = models.TextField(blank=True, default="")
    log_entry = models.ForeignKey(
        "DecisionLogEntry", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="agent_calls",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"AgentCall #{self.id} ({self.role})"


class DecisionLogEntry(models.Model):
    """An append-only entry in the hash-chained decision log."""

    ACTOR_KINDS = [("user", "user"), ("agent", "agent"), ("system", "system")]

    actor_kind = models.CharField(max_length=6, choices=ACTOR_KINDS)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
        related_name="log_entries",
    )
    agent_version = models.CharField(max_length=20, blank=True, default="")
    model = models.CharField(max_length=60, blank=True, default="")
    prompt_version = models.CharField(max_length=20, blank=True, default="")
    action = models.CharField(max_length=40)
    subject_type = models.CharField(max_length=30, blank=True, default="")
    subject_id = models.PositiveBigIntegerField(null=True, blank=True)
    detail = models.JSONField(default=dict, blank=True)
    prev_hash = models.CharField(max_length=64)
    hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField()

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["subject_type", "subject_id", "id"]),
        ]

    def __str__(self):
        return f"#{self.id} {self.action}"
