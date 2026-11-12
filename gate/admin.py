from django.contrib import admin

from .models import Flaw, FlawResponse, Recommendation


@admin.register(Recommendation)
class RecommendationAdmin(admin.ModelAdmin):
    list_display = ("id", "type", "gate_status", "decision", "tender", "incident")
    list_filter = ("type", "gate_status", "decision")


@admin.register(Flaw)
class FlawAdmin(admin.ModelAdmin):
    list_display = ("id", "recommendation", "round", "category", "severity", "status")
    list_filter = ("severity", "status", "category")


@admin.register(FlawResponse)
class FlawResponseAdmin(admin.ModelAdmin):
    list_display = ("id", "flaw", "choice")
