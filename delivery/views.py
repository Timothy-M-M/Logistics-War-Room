"""Delivery views (P9): receiving and inspection."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.roles import ROLE_RECEIVING

from .models import Delivery


@login_required
@role_required(ROLE_RECEIVING)
def receipt_list(request):
    deliveries = Delivery.objects.all()
    return render(request, "delivery/receipt_list.html", {"deliveries": deliveries})


@login_required
@role_required(ROLE_RECEIVING)
def receipt_detail(request, pk):
    delivery = get_object_or_404(Delivery, pk=pk)
    return render(request, "delivery/receipt_detail.html", {"delivery": delivery})


@login_required
@role_required(ROLE_RECEIVING)
def receive_goods(request):
    from contracts.models import LPO
    error = None
    if request.method == "POST":
        try:
            lpo = get_object_or_404(LPO, pk=request.POST.get("lpo_id"))
            lines = [
                {"lpo_line_id": lid, "quantity_received": request.POST.get(f"qty_{lid}", 0) or 0}
                for lid in request.POST.getlist("line_ids")
            ]
            from . import services
            services.receive(officer=request.user, lpo=lpo, lines=lines)
            return redirect("delivery:receipt_list")
        except (services.DeliveryError, ValueError) as exc:
            error = str(exc)
    lpos = []
    try:
        from contracts.models import LPO as _LPO
        lpos = _LPO.objects.filter(status__in=["Approved", "Issued"])
    except Exception:
        pass
    return render(request, "delivery/receive_goods.html", {"lpos": lpos, "error": error})
