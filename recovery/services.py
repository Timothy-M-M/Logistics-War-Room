"""Recovery services (P4/P5): shipment linking, incident detection, tariff
pricing and recovery-option ranking.

The detector is ordinary code that compares dates and durations against two
configurable thresholds; it makes no model call (SDS 2.3).
"""

from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal

from django.conf import settings
from django.db.models import Sum

from agents import coordinating_agent, proposing_agent
from audit import services as audit_log
from common.model_client import AgentFailed

from .models import (Container, ExposureCalc, Incident, IncidentShipment,
                     Shipment, Tariff, TariffLine)


class RecoveryError(Exception):
    pass


def load_tariff():
    """Load the carrier tariff from the version-controlled file (D4). Idempotent."""
    path = settings.TARIFF_FILE
    if not path.exists():
        return 0
    data = json.loads(path.read_text(encoding="utf-8"))
    created = 0
    for entry in data:
        tariff, made = Tariff.objects.update_or_create(
            carrier=entry["carrier"], version=entry["version"],
            defaults={
                "captured_on": date.fromisoformat(entry.get("captured_on", "2026-01-01")),
                "source": entry.get("source", ""),
            },
        )
        created += 1 if made else 0
        for line in entry.get("lines", []):
            TariffLine.objects.update_or_create(
                tariff=tariff,
                container_size=line["container_size"],
                container_type=line["container_type"],
                kind=line["kind"],
                from_day=line["from_day"],
                defaults={
                    "free_days": line.get("free_days", 0),
                    "to_day": line.get("to_day", line["from_day"]),
                    "daily_rate": line["daily_rate"],
                },
            )
    return created


def link_shipment(*, operator, lpo, vessel, voyage, carrier, original_eta,
                  current_eta, free_time_days, containers):
    """Link a shipment (with its containers) to an LPO (REQ-56)."""
    shipment = Shipment.objects.create(
        lpo=lpo, vessel=vessel, voyage=voyage, carrier=carrier,
        original_eta=original_eta, current_eta=current_eta,
        free_time_days=free_time_days,
    )
    for c in containers:
        Container.objects.create(shipment=shipment, **c)
    audit_log.log(
        actor_kind="user", actor=operator, action="shipment_linked",
        subject_type="lpo", subject_id=lpo.id,
        detail={"shipment_id": shipment.id},
    )
    return shipment


def _tier_cost(lines, chargeable_days, free_days):
    total = Decimal("0")
    steps = []
    for line in sorted(lines, key=lambda l: l.from_day):
        start = max(line.from_day, free_days + 1)
        end = line.to_day
        cap = free_days + chargeable_days
        days = max(0, min(end, cap) - start + 1)
        if days <= 0:
            continue
        total += line.daily_rate * days
        steps.append(f"days {start}-{min(end, cap)}: {days} x {line.daily_rate}")
    return total, steps


def price_exposure(container, chargeable_days):
    """Price demurrage + detention from the carrier tariff (REQ-61 to REQ-64).

    Returns a dict; ``priced`` is False when no tariff line applies, and the
    system never substitutes an estimate (REQ-64).
    """
    tariff = Tariff.objects.filter(carrier=container.shipment.carrier).order_by("-id").first()
    if tariff is None:
        return {"priced": False, "reason": "no tariff for this carrier", "amount": Decimal("0"),
                "dem": None, "det": None, "version": None, "steps": ""}

    result = {"priced": True, "version": tariff.version, "steps": [], "amount": Decimal("0")}
    total = Decimal("0")
    for kind in ("demurrage", "detention"):
        lines = list(tariff.lines.filter(
            container_size=container.size, container_type=container.type, kind=kind,
        ))
        if not lines:
            result["priced"] = False
            result["reason"] = f"no tariff line for {container.size}/{container.type} {kind}"
            result[kind] = None
            return result
        free_days = lines[0].free_days
        subtotal, steps = _tier_cost(lines, chargeable_days, free_days)
        result[kind] = subtotal
        total += subtotal
        result["steps"] += steps
    result["amount"] = total
    return result


def _incident_delay_hours(incident):
    d = incident.detail or {}
    return float(d.get("eta_slip_hours") or d.get("anchor_wait_hours") or 0)


def recover(incident):
    """Collect recovery options, price each, rank by total cost, and send the
    leading option to the gate (REQ-65 to REQ-69)."""
    shipments = list(Shipment.objects.filter(
        incidents__incident=incident,
    ).prefetch_related("containers"))

    shipment_summaries = [
        {"id": s.id, "vessel": s.vessel, "voyage": s.voyage, "carrier": s.carrier,
         "containers": [{"number": c.number, "size": c.size, "type": c.type}
                        for c in s.containers.all()]}
        for s in shipments
    ]
    try:
        kinds = coordinating_agent.run_recovery(incident.detail, shipment_summaries)["kinds"]
    except AgentFailed as exc:
        audit_log.log(actor_kind="agent", action="agent_failed",
                      subject_type="incident", subject_id=incident.id, detail={"role": "coordinating"})
        kinds = []

    base_hours = _incident_delay_hours(incident)
    options = []
    for kind in kinds:
        try:
            out = proposing_agent.run(kind, incident.detail, shipment_summaries)
        except AgentFailed:
            audit_log.log(actor_kind="agent", action="agent_failed",
                          subject_type="incident", subject_id=incident.id,
                          detail={"role": f"proposing:{kind}"})
            continue

        exposure_total = Decimal("0")
        priced = True
        exposure_steps = []
        for shipment in shipments:
            for container in shipment.containers.all():
                days_beyond = _chargeable_days(base_hours, out.get("time_effect"),
                                               shipment.free_time_days)
                exposure = price_exposure(container, days_beyond)
                if not exposure["priced"]:
                    priced = False
                else:
                    exposure_total += exposure["amount"]
                    exposure_steps += exposure["steps"]
                ExposureCalc.objects.create(
                    incident=incident, container=container,
                    tariff_line=None, option_kind=kind,
                    days_beyond=days_beyond, amount=exposure["amount"],
                    priced=exposure["priced"], steps="; ".join(exposure["steps"]),
                )
        out["exposure"] = float(exposure_total) if priced else None
        out["exposure_steps"] = exposure_steps
        out["priced"] = priced
        options.append(out)
        audit_log.log(actor_kind="agent", action="option_priced",
                      subject_type="incident", subject_id=incident.id,
                      detail={"option_kind": kind, "priced": priced})

    if not options:
        incident.status = "No options"
        incident.save(update_fields=["status"])
        audit_log.log(actor_kind="system", action="recovery_ranked",
                      subject_type="incident", subject_id=incident.id,
                      detail={"options": 0})
        return None

    # Rank by total priced cost, then shorter time effect; unpriced last (SDS P5).
    options.sort(key=lambda o: (
        0 if o.get("priced") else 1,
        float(o.get("exposure") or 0) + float(o.get("extra_cost") or 0),
        float(o.get("time_effect") or 0),
    ))
    audit_log.log(actor_kind="system", action="recovery_ranked",
                  subject_type="incident", subject_id=incident.id,
                  detail={"options": len(options)})

    leading = options[0]
    from gate import services as gate_services
    recommendation = gate_services.create_recommendation(
        rec_type="recovery",
        option={
            "option_kind": leading.get("option_kind"),
            "extra_cost": leading.get("extra_cost"),
            "time_effect": leading.get("time_effect"),
            "exposure": leading.get("exposure"),
            "assumptions": leading.get("assumptions", []),
            "evidence": leading.get("evidence", ""),
        },
        evidence={"priced": leading.get("priced"), "steps": leading.get("exposure_steps", []),
                  "ranked_options": [o.get("option_kind") for o in options]},
        incident=incident,
    )
    return {"recommendation": recommendation, "options": options}


def _chargeable_days(base_hours, time_effect, free_time_days):
    effect = float(time_effect or 0)
    total_days = (base_hours + effect) / 24.0
    return max(0, int(total_days - free_time_days))


def run_detector(scenario_file):
    """Read a scenario file and raise (or merge) incidents (REQ-57 to REQ-60)."""
    path = settings.SCENARIO_DIR / scenario_file
    data = json.loads(path.read_text(encoding="utf-8"))
    raised = []
    for event in data.get("events", []):
        vessel = data.get("vessel") or event.get("vessel")
        voyage = data.get("voyage") or event.get("voyage")
        shipments = Shipment.objects.filter(vessel=vessel, voyage=voyage)
        if not shipments.exists():
            continue
        slip = float(event.get("eta_slip_hours", 0) or 0)
        anchor = float(event.get("anchor_wait_hours", 0) or 0)
        if slip > settings.ETA_SLIP_THRESHOLD_HOURS or anchor > settings.ANCHOR_WAIT_THRESHOLD_HOURS:
            trigger = "eta_slip" if slip > settings.ETA_SLIP_THRESHOLD_HOURS else "anchor_wait"
            # Merge into an existing open incident for these shipments.
            incident = Incident.objects.filter(
                incident_shipments__shipment__in=shipments, status="Open",
            ).distinct().first()
            if incident is None:
                incident = Incident.objects.create(
                    trigger=trigger,
                    detail={"vessel": vessel, "voyage": voyage,
                            "eta_slip_hours": slip, "anchor_wait_hours": anchor},
                )
                for s in shipments:
                    IncidentShipment.objects.get_or_create(incident=incident, shipment=s)
                audit_log.log(actor_kind="system", action="incident_raised",
                              subject_type="incident", subject_id=incident.id,
                              detail={"vessel": vessel, "voyage": voyage, "trigger": trigger})
                raised.append(incident)
    return raised
