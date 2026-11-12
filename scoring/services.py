"""Scoring services (P3): market benchmark and value-for-money ranking.

The weights on a tender total 100, so each term is already in points and the
total is out of 100 (SDS P3).
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db.models import Max

from agents import coordinating_agent, market_research_agent
from audit import services as audit_log
from common.model_client import AgentFailed

from .models import BenchmarkResult, Ranking, ReferencePrice, Score


class GapCheckRequired(Exception):
    """Raised when two evaluators differ by more than 20 points without a justification."""

    def __init__(self, criterion, evaluators):
        self.criterion = criterion
        self.evaluators = evaluators
        super().__init__(f"Justification required on {criterion.name}")


def _kind_weight(tender, kind):
    return sum((c.weight for c in tender.criteria.filter(kind=kind)), Decimal("0"))


def _required_days(tender):
    agg = tender.spec_lines.aggregate(max_date=Max("required_date"))
    max_date = agg["max_date"]
    if max_date is None:
        return 0
    return max(0, (max_date - tender.closing_at.date()).days)


def load_reference_prices():
    """Load reference prices from the version-controlled file (D4). Idempotent."""
    path = settings.REFERENCE_PRICE_FILE
    if not path.exists():
        return 0
    data = json.loads(path.read_text(encoding="utf-8"))
    created = 0
    for row in data:
        _, made = ReferencePrice.objects.update_or_create(
            item=row["item"],
            defaults={
                "low": row["low"], "high": row["high"],
                "source": row.get("source", ""),
                "source_date": date.fromisoformat(row.get("source_date", "2026-01-01")),
            },
        )
        created += 1 if made else 0
    return created


def benchmark(tender):
    """Compare bid lines with reference prices and compute the benchmark index
    (REQ-20 to REQ-24). Never invents a reference (REQ-21)."""
    from procurement.services import eligible_bids

    threshold = Decimal(str(settings.PRICE_ANOMALY_THRESHOLD))
    results = []
    for bid in eligible_bids(tender):
        met = 0
        total = tender.spec_lines.count()
        for line in bid.lines.select_related("spec_line").all():
            ref = ReferencePrice.objects.filter(item=line.spec_line.item).first()
            if ref is None:
                line.price_flag = "no reference"
            else:
                mid = (ref.low + ref.high) / 2
                if line.unit_price > mid * (1 + threshold):
                    line.price_flag = "unusually high"
                elif line.unit_price < mid * (1 - threshold):
                    line.price_flag = "unusually low"
                else:
                    line.price_flag = "none"
            line.save(update_fields=["price_flag"])
            if line.marked_met:
                met += 1

        index_value = Decimal(met) / Decimal(total) * 100 if total else Decimal("0")
        result, _ = BenchmarkResult.objects.update_or_create(
            bid=bid,
            defaults={
                "index_value": index_value,
                "source": "reference price file",
                "method": "share of specification lines marked met by the Procurement Officer",
                "source_date": date.today(),
            },
        )
        results.append(result)

    audit_log.log(
        actor_kind="system", action="benchmark_run",
        subject_type="tender", subject_id=tender.id,
    )
    return results


def rank_bids(tender, *, actor):
    """Score every compliant bid, total the value for money, rank, and hand the
    coordinating agent the numbers to draft from (REQ-25 to REQ-30)."""
    from procurement.services import eligible_bids

    bids = eligible_bids(tender)
    if not bids:
        return None

    _check_score_gap(tender, bids)

    benchmark_index = {}
    for b in bids:
        br = b.benchmark.first()
        benchmark_index[b.id] = br.index_value if br else Decimal("0")

    lowest = min(b.total_price for b in bids)
    w_bench = _kind_weight(tender, "benchmark")
    w_price = _kind_weight(tender, "price")
    w_delivery = _kind_weight(tender, "delivery")
    required_days = _required_days(tender)

    rows = []
    for bid in bids:
        tech = Decimal("0")
        for c in tender.criteria.filter(kind="technical"):
            vals = [s.value for s in bid.scores.filter(criterion=c)]
            mean = sum(vals, Decimal("0")) / Decimal(len(vals)) if vals else Decimal("0")
            tech += c.weight * mean / Decimal("100")

        bench = w_bench * benchmark_index.get(bid.id, Decimal("0")) / Decimal("100")
        price = w_price * lowest / bid.total_price if bid.total_price else Decimal("0")
        delivery = w_delivery
        if required_days > 0 and bid.lead_days > 0:
            delivery = w_delivery * min(Decimal("1"), Decimal(required_days) / Decimal(bid.lead_days))

        total = tech + bench + price + delivery
        rows.append((bid, tech, bench, price, delivery, total))

    rows.sort(key=lambda r: r[5], reverse=True)
    ties = [r[5] for r in rows]
    for position, (bid, tech, bench, price, delivery, total) in enumerate(rows, start=1):
        Ranking.objects.update_or_create(
            tender=tender, bid=bid,
            defaults={
                "technical_pts": tech, "benchmark_pts": bench, "price_pts": price,
                "delivery_pts": delivery, "total": total, "rank": position,
                "tie": ties.count(total) > 1,
            },
        )

    audit_log.log(
        actor_kind="user", actor=actor, action="ranking_run",
        subject_type="tender", subject_id=tender.id,
    )

    top = rows[0]
    runner = rows[1] if len(rows) > 1 else rows[0]
    draft = coordinating_agent.run_award(
        top_bid={"supplier_name": top[0].supplier.name, "bid_id": top[0].id},
        runner_up={"supplier_name": runner[0].supplier.name, "bid_id": runner[0].id},
        components={
            "technical": float(top[1]), "benchmark": float(top[2]),
            "price": float(top[3]), "delivery": float(top[4]), "total": float(top[5]),
        },
        flags={"ties": ties.count(top[5]) > 1},
    )

    return {
        "rankings": rows,
        "draft": draft,
        "top_bid": top[0],
        "runner_bid": runner[0],
    }


def _check_score_gap(tender, bids):
    """Blind-scoring gap rule: a gap above 20 points on a criterion needs a
    justification from the two evaluators (REQ-29)."""
    threshold = Decimal(str(settings.SCORE_GAP_THRESHOLD))
    for criterion in tender.criteria.all():
        scores = list(Score.objects.filter(criterion=criterion, bid__in=bids))
        if len(scores) < 2:
            continue
        low = min(scores, key=lambda s: s.value)
        high = max(scores, key=lambda s: s.value)
        if high.value - low.value > threshold:
            evaluators = {s.evaluator for s in (low, high) if not s.justification}
            if evaluators:
                raise GapCheckRequired(criterion, evaluators)


def _mkt_research_for_missing_line(line):
    """Return a reference range for a line with no table entry (REQ-21)."""
    try:
        out = market_research_agent.run(line.spec_line.item, line.spec_line.technical_spec)
        if out.get("low") is not None and out.get("high") is not None:
            return Decimal(str(out["low"])), Decimal(str(out["high"]))
    except AgentFailed:
        pass
    return None
