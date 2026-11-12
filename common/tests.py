"""Core tests: the hash-chained decision log and the fail-closed review gate.

Run with:  python manage.py test common
"""

from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from audit import services as audit
from audit.models import DecisionLogEntry
from common.model_client import AgentFailed
from gate import services as gate
from gate.models import Recommendation


def _make_user(role="Approving Authority", username="approver"):
    from accounts.models import User
    return User.objects.create_user(username=username, password="pw", role=role)


def _make_tender():
    from procurement.models import Tender
    return Tender.objects.create(
        reference="T-001", title="Test tender", issuer="Test", budget_ceiling=1000,
        currency="KES", closing_at=timezone.now() + timedelta(days=1), status="Published",
    )


def _make_recommendation(rec_type="award", tender=None):
    return Recommendation.objects.create(
        type=rec_type, option={"kind": "test"}, evidence={}, tender=tender,
    )


class DecisionLogTests(TestCase):
    def test_chain_is_intact(self):
        for i in range(5):
            audit.log(actor_kind="system", action=f"test_{i}")
        result, broken = audit.integrity_check()
        self.assertEqual(result, "intact")
        self.assertIsNone(broken)

    def test_tamper_is_detected(self):
        audit.log(actor_kind="system", action="original")
        entry = DecisionLogEntry.objects.order_by("-id").first()
        entry.detail = {"tampered": True}
        entry.save(update_fields=["detail"])
        result, broken = audit.integrity_check()
        self.assertEqual(result, "broken at entry")
        self.assertEqual(broken, entry.id)


class GateFailClosedTests(TestCase):
    def test_fails_closed_when_review_call_fails(self):
        rec = _make_recommendation(tender=_make_tender())
        with mock.patch("agents.review_agent.run", side_effect=AgentFailed("boom")):
            gate.run_gate(rec)
        rec.refresh_from_db()
        self.assertEqual(rec.gate_status, "Review failed")

    def test_clears_when_no_flaw_found(self):
        rec = _make_recommendation(tender=_make_tender())
        with mock.patch("agents.review_agent.run", return_value={"flaw_found": False}):
            gate.run_gate(rec)
        rec.refresh_from_db()
        self.assertEqual(rec.gate_status, "Cleared")


class GateApprovalTests(TestCase):
    def test_approval_blocked_unless_cleared(self):
        user = _make_user()
        rec = _make_recommendation(tender=_make_tender())
        with self.assertRaises(gate.GateError):
            gate.approve(user, rec, "approve")

    def test_creator_cannot_approve_own_award(self):
        creator = _make_user(role="Procurement Officer", username="creator")
        tender = _make_tender()
        tender.created_by = creator
        tender.save(update_fields=["created_by"])
        rec = _make_recommendation(tender=tender)
        rec.gate_status = "Cleared"
        rec.save(update_fields=["gate_status"])
        with self.assertRaises(gate.GateError):
            gate.approve(creator, rec, "approve")

    def test_reject_requires_reason(self):
        user = _make_user()
        rec = _make_recommendation(tender=_make_tender())
        rec.gate_status = "Cleared"
        rec.save(update_fields=["gate_status"])
        with self.assertRaises(gate.GateError):
            gate.approve(user, rec, "reject", reason="")


class ThreeWayMatchTests(TestCase):
    def test_rejected_goods_are_not_payable(self):
        from contracts.models import Contract, LPO, LPOLine, Negotiation
        from delivery.models import Delivery, InspectionReport
        from payments.models import Invoice
        from procurement.models import SpecLine, Supplier, Tender

        tender = _make_tender()
        line = SpecLine.objects.create(tender=tender, item="Widget", quantity=10,
                                       unit="pcs", required_date="2027-01-01")
        supplier = Supplier.objects.create(name="S")
        negotiation = Negotiation.objects.create(recommendation=_make_recommendation(tender=tender))
        contract = Contract.objects.create(negotiation=negotiation, value=1000, currency="KES")
        lpo = LPO.objects.create(contract=contract, number="LPO-0001")
        lpo_line = LPOLine.objects.create(lpo=lpo, spec_line=line, quantity=10, agreed_price=100)
        delivery = Delivery.objects.create(lpo=lpo, received_on=timezone.now().date())
        InspectionReport.objects.create(delivery=delivery, lpo_line=lpo_line,
                                        quantity_received=10, quantity_accepted=0,
                                        result="Rejected")
        invoice = Invoice.objects.create(lpo=lpo, supplier=supplier, number="INV-1",
                                         date=timezone.now().date(), amount=1000)

        from payments import services as payments
        payments.three_way_match(invoice)
        invoice.refresh_from_db()
        self.assertIn("rejected goods", invoice.flags)
        self.assertEqual(invoice.payable_total, Decimal("0"))
