"""Scoring views (P3): assigned bids and the benchmark/rank trigger."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from accounts.decorators import role_required
from accounts.roles import ROLE_EVALUATOR, ROLE_PROCUREMENT

from . import services
from .models import Score


@login_required
@role_required(ROLE_EVALUATOR)
def assigned_bids(request):
    from procurement.models import Bid
    bids = Bid.objects.filter(tender__status__in=["Published", "Closed"])
    return render(request, "scoring/assigned_bids.html", {"bids": bids})


@login_required
@role_required(ROLE_PROCUREMENT)
def rank_tender(request, pk):
    from procurement.models import Tender
    tender = get_object_or_404(Tender, pk=pk)
    error = None
    result = None
    if request.method == "POST":
        try:
            services.benchmark(tender)
            result = services.rank_bids(tender, actor=request.user)
        except services.GapCheckRequired as exc:
            error = f"Justification required on '{exc.criterion.name}' before ranking."
    return render(request, "scoring/rank_tender.html",
                  {"tender": tender, "result": result, "error": error})
