"""Contract views (P8): negotiations, contracts and LPOs."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.roles import ROLE_PROCUREMENT

from . import services
from .models import Contract, LPO, Negotiation


@login_required
@role_required(ROLE_PROCUREMENT)
def negotiation_list(request):
    negotiations = Negotiation.objects.all()
    return render(request, "contracts/negotiation_list.html", {"negotiations": negotiations})


@login_required
@role_required(ROLE_PROCUREMENT)
def lpo_list(request):
    lpos = LPO.objects.all()
    return render(request, "contracts/lpo_list.html", {"lpos": lpos})


@login_required
@role_required(ROLE_PROCUREMENT)
def lpo_detail(request, pk):
    lpo = get_object_or_404(LPO, pk=pk)
    return render(request, "contracts/lpo_detail.html", {"lpo": lpo})


@login_required
@role_required(ROLE_PROCUREMENT)
def finalise_contract(request, pk):
    negotiation = get_object_or_404(Negotiation, pk=pk)
    error = None
    if request.method == "POST":
        try:
            services.finalise_contract(
                officer=request.user, negotiation=negotiation,
                value=request.POST["value"], currency=request.POST["currency"],
                expires_on=request.POST.get("expires_on") or None,
            )
            return redirect("contracts:negotiation_list")
        except (services.ContractError, ValueError) as exc:
            error = str(exc)
    return render(request, "contracts/finalise_contract.html",
                  {"negotiation": negotiation, "error": error})
