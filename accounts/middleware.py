"""Idle-session middleware (SRS 4.1, REQ-6): end sessions idle for too long."""

import time

from django.conf import settings
from django.contrib.auth import logout


class IdleTimeoutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            last = request.session.get("last_activity")
            now = time.time()
            if last is not None and (now - last) > settings.SESSION_IDLE_MINUTES * 60:
                logout(request)
            else:
                request.session["last_activity"] = now
        return self.get_response(request)
