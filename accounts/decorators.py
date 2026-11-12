"""Role and permission decorators (SDS 7.1: one check on every view)."""

from functools import wraps

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .roles import can


def role_required(*roles):
    """Restrict a view to the given roles; deny everyone else (403)."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("accounts:login")
            if request.user.role not in roles:
                raise PermissionDenied("Your role cannot access this action.")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


def permission_required(action):
    """Restrict a view to roles whose permission map allows ``action``."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("accounts:login")
            if not can(request.user.role, action):
                messages.error(request, "Your role cannot perform this action.")
                raise PermissionDenied("Action not permitted for this role.")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
