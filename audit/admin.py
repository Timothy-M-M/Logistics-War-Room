from django.contrib import admin

from .models import AgentCall, DecisionLogEntry


@admin.register(DecisionLogEntry)
class DecisionLogEntryAdmin(admin.ModelAdmin):
    list_display = ("id", "created_at", "actor_kind", "actor", "action",
                    "subject_type", "subject_id", "hash")
    list_filter = ("actor_kind", "action")
    search_fields = ("action", "subject_type", "hash")
    readonly_fields = [f.name for f in DecisionLogEntry._meta.fields]


@admin.register(AgentCall)
class AgentCallAdmin(admin.ModelAdmin):
    list_display = ("id", "created_at", "role", "model", "ok", "duration_ms")
    list_filter = ("role", "model", "ok")
    readonly_fields = [f.name for f in AgentCall._meta.fields]
