"""WSGI config for the Logistics War Room project."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "logistics_war_room.settings")

application = get_wsgi_application()
