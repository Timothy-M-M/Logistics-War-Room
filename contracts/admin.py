from django.contrib import admin

from .models import Contract, LPO, LPOLine, NegotiatedTerm, Negotiation


@admin.register(Negotiation)
class NegotiationAdmin(admin.ModelAdmin):
    list_display = ("id", "recommendation", "status")


@admin.register(NegotiatedTerm)
class NegotiatedTermAdmin(admin.ModelAdmin):
    list_display = ("id", "negotiation", "term", "value", "superseded_at")


@admin.register(Contract)
class ContractAdmin(admin.ModelAdmin):
    list_display = ("id", "negotiation", "value", "currency", "status", "version")


@admin.register(LPO)
class LPOAdmin(admin.ModelAdmin):
    list_display = ("id", "number", "contract", "status", "approved_by")


@admin.register(LPOLine)
class LPOLineAdmin(admin.ModelAdmin):
    list_display = ("id", "lpo", "spec_line", "quantity", "agreed_price")
