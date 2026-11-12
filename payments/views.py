"""Payment views (P10): invoices and payment vouchers."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.roles import ROLE_FINANCE

from .models import Invoice


@login_required
@role_required(ROLE_FINANCE)
def invoice_list(request):
    invoices = Invoice.objects.all()
    return render(request, "payments/invoice_list.html", {"invoices": invoices})


@login_required
@role_required(ROLE_FINANCE)
def invoice_detail(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    return render(request, "payments/invoice_detail.html", {"invoice": invoice})


@login_required
@role_required(ROLE_FINANCE)
def run_match(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    from . import services
    services.three_way_match(invoice)
    return redirect("payments:invoice_detail", invoice.id)
