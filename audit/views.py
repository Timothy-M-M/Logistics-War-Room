"""Audit views (P11): integrity check, decision trail, and exports."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from common import pdf_builder

from . import services


@login_required
def integrity_check_view(request):
    if request.user.role != "Auditor" and not request.user.is_superuser:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied

    result, broken_id = services.integrity_check()
    return render(request, "audit/integrity_check.html", {
        "result": result,
        "broken_id": broken_id,
    })


@login_required
def trail_search(request):
    if request.user.role != "Auditor" and not request.user.is_superuser:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied

    subject_type = request.GET.get("subject_type", "").strip()
    subject_id = request.GET.get("subject_id", "").strip()
    entries = []
    summary = []
    if subject_type and subject_id:
        entries = list(services.trail(subject_type, subject_id))
        summary = _summarise(entries)
    return render(request, "audit/trail.html", {
        "subject_type": subject_type,
        "subject_id": subject_id,
        "entries": entries,
        "summary": summary,
    })


@login_required
def trail_export(request):
    if request.user.role != "Auditor" and not request.user.is_superuser:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied

    subject_type = request.GET.get("subject_type", "").strip()
    subject_id = request.GET.get("subject_id", "").strip()
    entries = list(services.trail(subject_type, subject_id))
    rows = [
        {
            "id": e.id,
            "time": e.created_at.isoformat(),
            "actor_kind": e.actor_kind,
            "actor": e.actor_id or "",
            "action": e.action,
            "subject_type": e.subject_type,
            "subject_id": e.subject_id or "",
            "model": e.model,
            "prompt_version": e.prompt_version,
            "hash": e.hash,
        }
        for e in entries
    ]
    return pdf_builder.csv_response(
        rows,
        ["id", "time", "actor_kind", "actor", "action", "subject_type",
         "subject_id", "model", "prompt_version", "hash"],
        f"decision_trail_{subject_type}_{subject_id}.csv",
    )


_ACTION_PHRASES = {
    "login": "signed in",
    "failed_login": "failed to sign in",
    "logout": "signed out (idle)",
    "denied": "was denied access to an action",
    "tender_created": "created a tender draft",
    "tender_published": "published a tender",
    "bid_submitted": "submitted a bid",
    "vetting_done": "completed supplier vetting",
    "compliance_confirmed": "confirmed a compliance check",
    "compliance_override": "overrode a compliance check",
    "benchmark_run": "ran the market benchmark",
    "ranking_run": "ranked the bids",
    "award_drafted": "drafted an award recommendation",
    "gate_submitted": "submitted a recommendation to review",
    "review_result": "produced a review result",
    "gate_failed": "failed the review call (fails closed)",
    "gate_cleared": "cleared the recommendation",
    "flaw_response": "responded to a review flaw",
    "human_decision": "made a human decision",
    "award_approved": "approved an award",
    "negotiation_opened": "opened a negotiation",
    "term_changed": "changed a negotiated term",
    "contract_finalised": "finalised a contract",
    "lpo_requested": "requested an LPO",
    "shipment_linked": "linked a shipment to an LPO",
    "incident_raised": "raised a disruption incident",
    "option_priced": "priced a recovery option",
    "recovery_ranked": "ranked recovery options",
    "goods_received": "recorded goods received",
    "inspection_done": "recorded an inspection",
    "loss_recorded": "recorded a loss incident",
    "invoice_captured": "captured an invoice",
    "match_run": "ran the three-way match",
    "voucher_prepared": "prepared a payment voucher",
    "payment_recorded": "recorded a payment",
    "agent_failed": "recorded a failed agent call",
    "evaluation_run": "ran an evaluation case",
    "panel_ranked": "recorded a panel ranking",
}


def _summarise(entries):
    phrases = []
    for e in entries:
        who = e.actor_kind
        verb = _ACTION_PHRASES.get(e.action, e.action)
        subject = ""
        if e.subject_type and e.subject_id:
            subject = f" on {e.subject_type} #{e.subject_id}"
        phrases.append(f"{who} {verb}{subject}")
    return phrases
