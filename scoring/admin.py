from django.contrib import admin

from .models import BenchmarkResult, Ranking, ReferencePrice, Score


@admin.register(ReferencePrice)
class ReferencePriceAdmin(admin.ModelAdmin):
    list_display = ("item", "low", "high", "source", "source_date")


@admin.register(BenchmarkResult)
class BenchmarkResultAdmin(admin.ModelAdmin):
    list_display = ("id", "bid", "index_value", "source_date")


@admin.register(Score)
class ScoreAdmin(admin.ModelAdmin):
    list_display = ("id", "bid", "criterion", "evaluator", "value")


@admin.register(Ranking)
class RankingAdmin(admin.ModelAdmin):
    list_display = ("id", "tender", "bid", "rank", "total", "tie")
