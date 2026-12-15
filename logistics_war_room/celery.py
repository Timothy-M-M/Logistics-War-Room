"""Celery application for the Logistics War Room.

Background tasks run here (async evaluation runs and the adversarial review
gate) so long model calls never block a page request (SDS 4.4).
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "logistics_war_room.settings")

app = Celery("logistics_war_room")

# Read broker/backend and task settings from Django settings with a CELERY_
# prefix (see settings.py).
app.config_from_object("django.conf:settings", namespace="CELERY")

# Discover task modules in every installed app (evaluation.tasks, gate.tasks, ...).
app.autodiscover_tasks()

# Import task modules explicitly as well, so the tasks are registered in every
# process (web and worker) regardless of when Django's app registry is ready.
from evaluation import tasks as _evaluation_tasks  # noqa: E402, F401
from gate import tasks as _gate_tasks  # noqa: E402, F401
