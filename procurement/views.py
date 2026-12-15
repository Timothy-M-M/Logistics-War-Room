"""Procurement views (P2): tenders, suppliers, bids."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import role_required
from accounts.roles import ROLE_PROCUREMENT, ROLE_SUPPLIER

from . import services
from .models import Bid, Supplier, Tender


@login_required
@role_required(ROLE_PROCUREMENT)
def tender_list(request):
    q = request.GET.get("q", "").strip()
    tenders = Tender.objects.all()
    if q:
        tenders = tenders.filter(
            Q(reference__icontains=q) | Q(title__icontains=q) | Q(issuer__icontains=q)
        )
    # HTMX requests (the live search box) get just the table fragment.
    template = "procurement/_tender_table.html" if request.headers.get("HX-Request") else "procurement/tender_list.html"
    return render(request, template, {"tenders": tenders, "q": q})


@login_required
@role_required(ROLE_PROCUREMENT)
def tender_create(request):
    error = None
    if request.method == "POST":
        try:
            spec_lines = _parse_spec_lines(request.POST.get("spec_lines", ""))
            criteria = _parse_criteria(request.POST.get("criteria", ""))
            tender = services.create_tender(
                created_by=request.user,
                reference=request.POST["reference"],
                title=request.POST["title"],
                issuer=request.POST["issuer"],
                budget_ceiling=request.POST["budget_ceiling"],
                currency=request.POST["currency"],
                destination=request.POST.get("destination", ""),
                delivery_terms=request.POST.get("delivery_terms", ""),
                closing_at=timezone.datetime.fromisoformat(request.POST["closing_at"]),
                spec_lines=spec_lines,
                criteria=criteria,
            )
            return redirect("procurement:tender_detail", tender.id)
        except (services.ValidationError, ValueError, KeyError) as exc:
            error = str(exc)
    return render(request, "procurement/tender_create.html", {"error": error})


@login_required
def tender_detail(request, pk):
    tender = get_object_or_404(Tender, pk=pk)
    bids = tender.bids.select_related("supplier").all()
    return render(request, "procurement/tender_detail.html",
                  {"tender": tender, "bids": bids})


@login_required
@role_required(ROLE_PROCUREMENT)
def supplier_list(request):
    suppliers = Supplier.objects.all()
    return render(request, "procurement/supplier_list.html", {"suppliers": suppliers})


@login_required
@role_required(ROLE_PROCUREMENT)
def supplier_detail(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    return render(request, "procurement/supplier_detail.html",
                  {"supplier": supplier, "checks": supplier.checks.all()})


@login_required
@role_required(ROLE_SUPPLIER)
def my_bids(request):
    supplier = getattr(request.user, "supplier_profile", None)
    bids = Bid.objects.filter(supplier=supplier) if supplier else Bid.objects.none()
    return render(request, "procurement/my_bids.html", {"bids": bids})


@login_required
@role_required(ROLE_SUPPLIER)
def bid_create(request, tender_id):
    tender = get_object_or_404(Tender, pk=tender_id)
    supplier = getattr(request.user, "supplier_profile", None)
    if supplier is None:
        raise PermissionDenied("No supplier profile is linked to this account.")
    error = None
    if request.method == "POST":
        try:
            spec_ids = [s.id for s in tender.spec_lines.all()]
            lines = [
                {"spec_line_id": sid, "unit_price": request.POST.get(f"price_{sid}") or 0}
                for sid in spec_ids
            ]
            services.submit_bid(
                tender=tender, supplier=supplier,
                lead_days=int(request.POST.get("lead_days", 0) or 0),
                transport=request.POST.get("transport", ""),
                insurance=request.POST.get("insurance", ""),
                lines=lines,
            )
            return redirect("procurement:my_bids")
        except (services.ValidationError, ValueError) as exc:
            error = str(exc)
    return render(request, "procurement/bid_create.html",
                  {"tender": tender, "error": error})


def _parse_spec_lines(raw):
    lines = []
    for row in raw.splitlines():
        row = row.strip()
        if not row:
            continue
        parts = [p.strip() for p in row.split("|")]
        if len(parts) < 4:
            raise services.ValidationError("Each specification line needs: item | quantity | unit | required_date (YYYY-MM-DD).")
        lines.append({
            "item": parts[0], "quantity": parts[1], "unit": parts[2],
            "required_date": parts[3], "technical_spec": parts[4] if len(parts) > 4 else "",
        })
    return lines


def _parse_criteria(raw):
    criteria = []
    for row in raw.splitlines():
        row = row.strip()
        if not row:
            continue
        parts = [p.strip() for p in row.split("|")]
        if len(parts) < 3:
            raise services.ValidationError("Each criterion needs: name | kind (technical/benchmark/price/delivery) | weight.")
        criteria.append({"name": parts[0], "kind": parts[1], "weight": parts[2]})
    return criteria
