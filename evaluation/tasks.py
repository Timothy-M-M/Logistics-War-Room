"""Celery tasks for the evaluation runner (P12)."""

from celery import shared_task


@shared_task
def run_incident_evaluation(incident_id):
    """Run a gate-on / gate-off evaluation for one incident asynchronously.

    Long model calls are kept off the page by running the pair of evaluation
    runs in a worker instead of inside the request/response cycle.
    """
    from evaluation import services
    from recovery.models import Incident

    try:
        incident = Incident.objects.get(id=incident_id)
    except Incident.DoesNotExist:
        return {"error": "incident not found", "incident_id": incident_id}

    off, on = services.run_evaluation_for_incident(incident)
    return {
        "incident_id": incident.id,
        "changed": on.changed,
        "gate_off_run_id": off.id,
        "gate_on_run_id": on.id,
    }
