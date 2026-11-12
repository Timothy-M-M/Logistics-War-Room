from django.contrib import admin

from .models import (Bid, BidLine, ComplianceCheck, Criterion, SpecLine, Supplier,
                     SupplierDocument, Tender)


@admin.register(Tender)
class TenderAdmin(admin.ModelAdmin):
    list_display = ("reference", "title", "status", "closing_at", "budget_ceiling")
    list_filter = ("status",)


@admin.register(SpecLine)
class SpecLineAdmin(admin.ModelAdmin):
    list_display = ("id", "tender", "item", "quantity", "unit")


@admin.register(Criterion)
class CriterionAdmin(admin.ModelAdmin):
    list_display = ("id", "tender", "name", "kind", "weight")


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "registration_no", "tax_pin", "email")


@admin.register(SupplierDocument)
class SupplierDocumentAdmin(admin.ModelAdmin):
    list_display = ("id", "supplier", "kind", "content_type", "size_bytes")


@admin.register(ComplianceCheck)
class ComplianceCheckAdmin(admin.ModelAdmin):
    list_display = ("id", "supplier", "tender", "check_type", "result")
    list_filter = ("result", "check_type")


@admin.register(Bid)
class BidAdmin(admin.ModelAdmin):
    list_display = ("id", "tender", "supplier", "total_price", "lead_days")


@admin.register(BidLine)
class BidLineAdmin(admin.ModelAdmin):
    list_display = ("id", "bid", "spec_line", "unit_price", "marked_met", "price_flag")
