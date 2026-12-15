"""Celery tasks for the adversarial review gate (P6)."""

from celery import shared_task


@shared_task
def review_recommendation(recommendation_id):
    """Run the adversarial review gate for a recommendation asynchronously.

    The gate fails closed; the result is written to the recommendation and the
    decision log by the gate service.
    """
    from gate import services
    from gate.models import Recommendation

    try:
        rec = Recommendation.objects.get(id=recommendation_id)
    except Recommendation.DoesNotExist:
        return {"error": "recommendation not found", "recommendation_id": recommendation_id}

    services.run_gate(rec)
    return {"recommendation_id": rec.id, "gate_status": rec.gate_status}
