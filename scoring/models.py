"""Scoring models (P3): reference prices, benchmark results, evaluator scores
and value-for-money rankings (SDS 5.6)."""

from django.conf import settings
from django.db import models


class ReferencePrice(models.Model):
    item = models.CharField(max_length=200)
    low = models.DecimalField(max_digits=14, decimal_places=2)
    high = models.DecimalField(max_digits=14, decimal_places=2)
    source = models.CharField(max_length=200)
    source_date = models.DateField()

    class Meta:
        ordering = ["item"]

    def __str__(self):
        return f"{self.item}: {self.low}–{self.high}"


class BenchmarkResult(models.Model):
    bid = models.ForeignKey("procurement.Bid", on_delete=models.CASCADE, related_name="benchmark")
    index_value = models.DecimalField(max_digits=5, decimal_places=2)
    source = models.CharField(max_length=200, blank=True, default="")
    method = models.TextField(blank=True, default="")
    source_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"Bid {self.bid_id} index {self.index_value}"


class Score(models.Model):
    bid = models.ForeignKey("procurement.Bid", on_delete=models.CASCADE, related_name="scores")
    criterion = models.ForeignKey("procurement.Criterion", on_delete=models.PROTECT, related_name="scores")
    evaluator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="scores")
    value = models.DecimalField(max_digits=5, decimal_places=2)
    comment = models.TextField(blank=True, default="")
    justification = models.TextField(blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["bid", "criterion", "evaluator"], name="uniq_score"
            ),
        ]

    def __str__(self):
        return f"{self.evaluator} on bid {self.bid_id} / {self.criterion.name}"


class Ranking(models.Model):
    tender = models.ForeignKey("procurement.Tender", on_delete=models.CASCADE, related_name="rankings")
    bid = models.ForeignKey("procurement.Bid", on_delete=models.CASCADE, related_name="rankings")
    technical_pts = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    benchmark_pts = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    price_pts = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    delivery_pts = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    rank = models.IntegerField(default=0)
    tie = models.BooleanField(default=False)

    class Meta:
        ordering = ["rank"]

    def __str__(self):
        return f"#{self.rank} bid {self.bid_id} = {self.total}"
