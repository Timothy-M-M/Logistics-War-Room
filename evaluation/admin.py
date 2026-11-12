from django.contrib import admin

from .models import EvaluationRun, PanelRanking


@admin.register(EvaluationRun)
class EvaluationRunAdmin(admin.ModelAdmin):
    list_display = ("id", "label", "tender", "incident", "sandbox", "changed")
    list_filter = ("label", "sandbox", "changed")


@admin.register(PanelRanking)
class PanelRankingAdmin(admin.ModelAdmin):
    list_display = ("id", "run", "reviewer_code", "flaw_verdict")
    list_filter = ("flaw_verdict",)
