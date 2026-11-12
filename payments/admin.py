from django.contrib import admin

from .models import Invoice, Payment, PaymentVoucher


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("id", "number", "supplier", "lpo", "amount", "match_result", "status")
    list_filter = ("match_result", "status")


@admin.register(PaymentVoucher)
class PaymentVoucherAdmin(admin.ModelAdmin):
    list_display = ("id", "invoice", "amount", "prepared_by", "approved_by")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "voucher", "reference", "method", "paid_on", "amount")
