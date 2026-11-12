"""Custom user model: a role field instead of a separate table (SDS 5.1)."""

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

from .roles import ROLE_CHOICES, ROLE_PROCUREMENT


class User(AbstractUser):
    role = models.CharField(max_length=32, choices=ROLE_CHOICES, default=ROLE_PROCUREMENT)
    # Expert Panelists are known only by their reviewer code (SRS 5.3, REQ-92).
    reviewer_code = models.CharField(max_length=10, blank=True, default="")
    failed_logins = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["username"]

    def is_locked(self):
        return self.locked_until is not None and self.locked_until > timezone.now()

    def lock(self, minutes):
        self.locked_until = timezone.now() + timezone.timedelta(minutes=minutes)

    def __str__(self):
        return self.get_full_name() or self.username
