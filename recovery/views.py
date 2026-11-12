"""Recovery views (P4/P5): shipments, incidents, detector and recovery trigger."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.roles import ROLE_LOGISTICS

from . import services
from .models import Incident, Shipment


@login_required
@role_required(ROLE_LOGISTICS)
def incident_list(request):
    incidents = Incident.objects.all()
    return render(request, "recovery/incident_list.html", {"incidents": incidents})


@login_required
@role_required(ROLE_LOGISTICS)
def incident_detail(request, pk):
    incident = get_object_or_404(Incident, pk=pk)
    return render(request, "recovery/incident_detail.html", {"incident": incident})


@login_required
@role_required(ROLE_LOGISTICS)
def shipment_list(request):
    shipments = Shipment.objects.all()
    return render(request, "recovery/shipment_list.html", {"shipments": shipments})


@login_required
@role_required(ROLE_LOGISTICS)
def link_shipment(request):
    from contracts.models import LPO
    error = None
    if request.method == "POST":
        try:
            lpo = get_object_or_404(LPO, pk=request.POST.get("lpo_id"))
            services.link_shipment(
                operator=request.user, lpo=lpo,
                vessel=request.POST["vessel"], voyage=request.POST["voyage"],
                carrier=request.POST["carrier"],
                original_eta=request.POST["original_eta"],
                current_eta=request.POST["current_eta"],
                free_time_days=int(request.POST.get("free_time_days", 0) or 0),
                containers=[{"number": request.POST.get("container_number", ""),
                             "size": request.POST.get("container_size", "20"),
                             "type": request.POST.get("container_type", "dry")}],
            )
            return redirect("recovery:shipment_list")
        except (ValueError, KeyError) as exc:
            error = str(exc)
    lpos = []
    try:
        from contracts.models import LPO as _LPO
        lpos = _LPO.objects.all()
    except Exception:
        pass
    return render(request, "recovery/link_shipment.html", {"lpos": lpos, "error": error})


@login_required
@role_required(ROLE_LOGISTICS)
def run_detector_view(request):
    from django.conf import settings
    import os
    scenarios = []
    if settings.SCENARIO_DIR.exists():
        scenarios = sorted(p.name for p in settings.SCENARIO_DIR.glob("*.json"))
    raised = []
    if request.method == "POST":
        filename = request.POST.get("scenario", "")
        if filename:
            raised = services.run_detector(filename)
            for incident in raised:
                services.recover(incident)
    return render(request, "recovery/run_detector.html",
                  {"scenarios": scenarios, "raised": raised})


@login_required
@role_required(ROLE_LOGISTICS)
def recover_view(request, pk):
    incident = get_object_or_404(Incident, pk=pk)
    result = services.recover(incident)
    if result and result.get("recommendation"):
        from gate import services as gate_services
        gate_services.run_gate(result["recommendation"])
    return redirect("recovery:incident_detail", incident.id)
