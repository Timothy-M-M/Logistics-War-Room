from django.contrib import admin

from .models import Delivery, InspectionReport, LossIncident


@admin.register(Delivery)
class DeliveryAdmin(admin.ModelAdmin):
    list_display = ("id", "lpo", "received_on", "received_by")


@admin.register(InspectionReport)
class InspectionReportAdmin(admin.ModelAdmin):
    list_display = ("id", "delivery", "lpo_line", "result", "quantity_accepted")
    list_filter = ("result",)


@admin.register(LossIncident)
class LossIncidentAdmin(admin.ModelAdmin):
    list_display = ("id", "delivery", "kind", "insurance_ref")
