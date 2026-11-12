"""Gate views (P6/P7): approval queue, approval screen, and flaw responses."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.roles import ROLE_APPROVER, ROLE_LOGISTICS

from . import services
from .models import Flaw, Recommendation


@login_required
@role_required(ROLE_APPROVER)
def award_queue(request):
    recs = Recommendation.objects.filter(type="award").order_by("-id")
    return render(request, "gate/award_queue.html", {"recs": recs})


@login_required
@role_required(ROLE_LOGISTICS)
def recovery_queue(request):
    recs = Recommendation.objects.filter(type="recovery").order_by("-id")
    return render(request, "gate/recovery_queue.html", {"recs": recs})


@login_required
def approval_screen(request, pk):
    rec = get_object_or_404(Recommendation, pk=pk)
    if request.user.role not in (ROLE_APPROVER, ROLE_LOGISTICS):
        raise PermissionDenied
    error = None
    if request.method == "POST":
        decision = request.POST.get("decision", "")
        reason = request.POST.get("reason", "")
        try:
            if rec.type == "award":
                services.decide_award(request.user, rec, decision, reason)
            else:
                services.decide_recovery(request.user, rec, decision, reason)
            return redirect("accounts:dashboard")
        except services.GateError as exc:
            error = str(exc)
    return render(request, "gate/approval_screen.html",
                  {"rec": rec, "flaws": rec.flaws.all(), "error": error})


@login_required
def respond_to_flaw(request, pk):
    flaw = get_object_or_404(Flaw, pk=pk)
    rec = flaw.recommendation
    if request.user.role not in (ROLE_APPROVER, ROLE_LOGISTICS) and not request.user.is_superuser:
        raise PermissionDenied
    error = None
    if request.method == "POST":
        choice = request.POST.get("choice", "")
        text = request.POST.get("text", "")
        revised = request.POST.get("revised_option", "") or None
        import json
        revised_json = None
        if revised:
            try:
                revised_json = json.loads(revised)
            except ValueError:
                error = "Revised option must be valid JSON."

        if not error:
            def _answer(fl, _round):
                return choice, text, revised_json
            services.run_gate(rec, answer_fn=_answer)
            return redirect("gate:approval_screen", rec.id)
    return render(request, "gate/respond_flaw.html", {"flaw": flaw, "rec": rec, "error": error})
