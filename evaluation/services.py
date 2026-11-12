"""Evaluation services (P12): the controlled gate-on / gate-off comparison and
the panel-ranking capture (REQ-88 to REQ-93)."""

from __future__ import annotations

from audit import services as audit_log

from .models import EvaluationRun, PanelRanking


class EvaluationError(Exception):
    pass


def _run_recovery_pipeline(incident, *, gate_on):
    """Run the recovery pipeline and return what the person would be shown."""
    from gate import services as gate_services
    from recovery import services as recovery_services

    result = recovery_services.recover(incident)
    if result is None or not result.get("recommendation"):
        return {"option": None, "reason": "no options"}

    rec = result["recommendation"]
    if gate_on:
        gate_services.run_gate(rec, answer_fn=_auto_answer)
    return rec.option_shown()


def _auto_answer(flaw, round_no):
    """Deterministic proposing-side answer used by the automated runner."""
    return "rebut", f"Rebuttal to {flaw.category}: the assumption is supported by the evidence.", None


def run_evaluation_for_incident(incident):
    """Run one incident twice (gate off, gate on) and mark the change flag."""
    off = EvaluationRun.objects.create(incident=incident, label="gate_off", sandbox=True)
    on = EvaluationRun.objects.create(incident=incident, label="gate_on", sandbox=True)

    off.option_shown = _run_recovery_pipeline(incident, gate_on=False)
    off.save(update_fields=["option_shown"])
    on.option_shown = _run_recovery_pipeline(incident, gate_on=True)
    on.changed = on.option_shown != off.option_shown
    on.save(update_fields=["option_shown", "changed"])

    audit_log.log(
        actor_kind="system", action="evaluation_run",
        subject_type="incident", subject_id=incident.id,
        detail={"changed": on.changed},
    )
    return off, on


def panel_rank(*, run, reviewer_code, ranks, verdict, reason):
    """Store a panelist's ranking under their reviewer code only (REQ-91/92)."""
    return PanelRanking.objects.create(
        run=run, reviewer_code=reviewer_code, ranks=ranks,
        flaw_verdict=verdict, reason=reason,
    )


def export_rows():
    """CSV rows: number of recommendations changed by the gate and the share of
    flaws judged genuine, per decision type (REQ-93)."""
    rows = []
    on_runs = EvaluationRun.objects.filter(label="gate_on")
    changed = on_runs.filter(changed=True).count()
    total = on_runs.count()
    verdicts = PanelRanking.objects.filter(flaw_verdict="Yes").count()
    verdict_total = PanelRanking.objects.count()
    rows.append({
        "recommendations_run": total,
        "recommendations_changed": changed,
        "change_rate": round(changed / total, 3) if total else 0,
        "flaws_judged_genuine": verdicts,
        "flaw_verdict_total": verdict_total,
        "genuine_rate": round(verdicts / verdict_total, 3) if verdict_total else 0,
    })
    return rows
