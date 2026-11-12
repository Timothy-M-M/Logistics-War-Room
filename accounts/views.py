"""Access and roles views (P1): login with lockout, logout, role dashboard."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .models import User


def login_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        user = None
        try:
            account = User.objects.get(username=username)
        except User.DoesNotExist:
            account = None

        if account is not None and account.is_locked():
            messages.error(request, "Invalid login.")
            return render(request, "registration/login.html")

        user = authenticate(request, username=username, password=password)
        if user is not None:
            account = user
            account.failed_logins = 0
            account.locked_until = None
            account.save(update_fields=["failed_logins", "locked_until"])
            login(request, user)
            request.session["last_activity"] = __import__("time").time()
            return redirect("accounts:dashboard")

        # One message whichever field was wrong (SDS P1).
        if account is not None:
            account.failed_logins += 1
            if account.failed_logins >= settings.LOGIN_LOCKOUT_ATTEMPTS:
                account.lock(settings.LOGIN_LOCKOUT_MINUTES)
                account.failed_logins = 0
                account.save(update_fields=["failed_logins", "locked_until"])
            else:
                account.save(update_fields=["failed_logins"])
        messages.error(request, "Invalid login.")

    return render(request, "registration/login.html")


def logout_view(request):
    logout(request)
    return redirect("accounts:login")


@login_required
def dashboard(request):
    user = request.user
    context = {
        "user": user,
        "role": user.role,
        "menu": _menu_for(user.role),
        "counts": _dashboard_counts(user),
    }
    return render(request, "accounts/dashboard.html", context)


def _menu_for(role):
    """The side menu lists only what a role may use (SDS 6.1)."""
    from .roles import ROLE_ADMIN, ROLE_AUDITOR, ROLE_APPROVER, ROLE_EVALUATOR, \
        ROLE_FINANCE, ROLE_LOGISTICS, ROLE_PANELIST, ROLE_PROCUREMENT, ROLE_RECEIVING, ROLE_SUPPLIER

    menu = [("accounts:dashboard", "Dashboard")]
    if role == ROLE_ADMIN:
        menu += [("admin:index", "Users and settings"), ("evaluation:index", "Evaluation runs")]
    if role == ROLE_PROCUREMENT:
        menu += [("procurement:tender_list", "Tenders"), ("procurement:supplier_list", "Suppliers"),
                 ("contracts:negotiation_list", "Negotiations"), ("contracts:lpo_list", "Contracts and LPOs")]
    if role == ROLE_EVALUATOR:
        menu += [("scoring:assigned_bids", "Bids to score"), ("delivery:inspection_list", "Inspections")]
    if role == ROLE_APPROVER:
        menu += [("gate:award_queue", "Awards waiting")]
    if role == ROLE_FINANCE:
        menu += [("payments:invoice_list", "Invoices and payments")]
    if role == ROLE_RECEIVING:
        menu += [("delivery:receipt_list", "Receiving")]
    if role == ROLE_LOGISTICS:
        menu += [("recovery:incident_list", "Incidents"), ("recovery:shipment_list", "Shipments")]
    if role == ROLE_AUDITOR:
        menu += [("audit:integrity_check", "Integrity check"), ("audit:trail_search", "Decision trail")]
    if role == ROLE_SUPPLIER:
        menu += [("procurement:my_bids", "My bids")]
    if role == ROLE_PANELIST:
        menu += [("evaluation:panel_rank", "Cases to rank")]
    return menu


def _dashboard_counts(user):
    """A small, role-aware set of waiting-items counts for the dashboard."""
    counts = {}
    try:
        from gate.models import Recommendation
        if user.role == "Approving Authority":
            counts["awards_waiting"] = Recommendation.objects.filter(type="award", decision="Pending", gate_status="Cleared").count()
        if user.role == "Logistics Operator":
            counts["recoveries_waiting"] = Recommendation.objects.filter(type="recovery", decision="Pending", gate_status="Cleared").count()
    except Exception:
        pass
    try:
        from procurement.models import Tender
        if user.role == "Procurement Officer":
            counts["open_tenders"] = Tender.objects.filter(status__in=["Draft", "Published"]).count()
    except Exception:
        pass
    return counts
