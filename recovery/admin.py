from django.contrib import admin

from .models import (Container, ExposureCalc, Incident, IncidentShipment,
                     Shipment, Tariff, TariffLine)


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = ("id", "vessel", "voyage", "carrier", "current_eta")


@admin.register(Container)
class ContainerAdmin(admin.ModelAdmin):
    list_display = ("id", "shipment", "number", "size", "type")


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ("id", "trigger", "status", "raised_at", "cleared_at")
    list_filter = ("trigger", "status")


@admin.register(IncidentShipment)
class IncidentShipmentAdmin(admin.ModelAdmin):
    list_display = ("id", "incident", "shipment")


@admin.register(Tariff)
class TariffAdmin(admin.ModelAdmin):
    list_display = ("id", "carrier", "version", "captured_on")


@admin.register(TariffLine)
class TariffLineAdmin(admin.ModelAdmin):
    list_display = ("id", "tariff", "container_size", "container_type", "kind", "daily_rate")


@admin.register(ExposureCalc)
class ExposureCalcAdmin(admin.ModelAdmin):
    list_display = ("id", "incident", "container", "option_kind", "amount", "priced")
