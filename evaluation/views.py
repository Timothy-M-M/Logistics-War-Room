"""Evaluation views (P12): the runner, panel ranking and CSV export."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.roles import ROLE_ADMIN, ROLE_PANELIST
from common import pdf_builder

from . import services
from .models import EvaluationRun


@login_required
@role_required(ROLE_ADMIN)
def index(request):
    runs = EvaluationRun.objects.all()
    return render(request, "evaluation/index.html", {"runs": runs})


@login_required
@role_required(ROLE_ADMIN)
def run_incident(request, pk):
    from recovery.models import Incident
    incident = get_object_or_404(Incident, pk=pk)
    off, on = services.run_evaluation_for_incident(incident)
    return render(request, "evaluation/run_result.html", {"off": off, "on": on})


@login_required
@role_required(ROLE_ADMIN)
def export(request):
    rows = services.export_rows()
    return pdf_builder.csv_response(
        rows,
        ["recommendations_run", "recommendations_changed", "change_rate",
         "flaws_judged_genuine", "flaw_verdict_total", "genuine_rate"],
        "evaluation_results.csv",
    )


@login_required
@role_required(ROLE_PANELIST)
def panel_rank(request):
    runs = EvaluationRun.objects.filter(label="gate_on")
    if request.method == "POST":
        run = get_object_or_404(EvaluationRun, pk=request.POST.get("run_id"))
        services.panel_rank(
            run=run,
            reviewer_code=request.user.reviewer_code or request.user.username,
            ranks=request.POST.get("ranks", "").split(","),
            verdict=request.POST.get("verdict", "No"),
            reason=request.POST.get("reason", "")[:400],
        )
        return redirect("accounts:dashboard")
    return render(request, "evaluation/panel_rank.html", {"runs": runs})
