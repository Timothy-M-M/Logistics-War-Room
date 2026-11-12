from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Seed a self-contained demo: users, a tender, bids, ranking, gate, and a recovery incident."

    def handle(self, *args, **options):
        self.stdout.write("Seeding demo data ...")
        _seed()
        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Log in with any username below and password 'demo-pass-123'."
        ))


def _seed():
    from datetime import timedelta

    from django.utils import timezone

    from accounts.models import User
    from accounts.roles import ALL_ROLES

    # 1. Reference data ------------------------------------------------------
    from recovery.services import load_tariff
    from scoring.services import load_reference_prices
    load_tariff()
    load_reference_prices()

    # 2. Users, one per role --------------------------------------------------
    users = {}
    password = "demo-pass-123"
    usernames = {
        "Administrator": "admin",
        "Procurement Officer": "procurement",
        "Evaluator": "evaluator",
        "Approving Authority": "approver",
        "Finance Officer": "finance",
        "Receiving Officer": "receiving",
        "Logistics Operator": "logistics",
        "Auditor": "auditor",
        "Supplier": "supplier",
        "Expert Panelist": "panelist",
    }
    for role, username in usernames.items():
        user, created = User.objects.get_or_create(username=username, defaults={"role": role})
        if created:
            user.set_password(password)
        user.role = role
        user.is_staff = role in ("Administrator",)
        user.save()
        users[role] = user
    users["Expert Panelist"].reviewer_code = "P-001"
    users["Expert Panelist"].save(update_fields=["reviewer_code"])

    # 3. Suppliers ------------------------------------------------------------
    from procurement.models import Supplier, SupplierDocument, Tender
    supplier_a, _ = Supplier.objects.get_or_create(
        name="Acme Imports Ltd", defaults={"registration_no": "REG-001", "tax_pin": "P0511"}
    )
    supplier_a.user = users["Supplier"]
    supplier_a.save(update_fields=["user"])
    supplier_b, _ = Supplier.objects.get_or_create(
        name="Coastal Traders Ltd", defaults={"registration_no": "REG-002", "tax_pin": "P0522"}
    )
    for sup in (supplier_a, supplier_b):
        for kind in ("incorporation", "tax_certificate", "audited_accounts", "previous_projects"):
            SupplierDocument.objects.get_or_create(
                supplier=sup, kind=kind,
                defaults={"file": f"media/{sup.name}/{kind}.pdf", "content_type": "PDF",
                          "sha256": "0" * 64, "size_bytes": 1024},
            )

    # 4. Tender + specification + criteria ------------------------------------
    closing = timezone.now() + timedelta(days=14)
    tender, created = Tender.objects.get_or_create(
        reference="FR-2026-001",
        defaults={
            "title": "Supply of steel coils and tyres", "issuer": "Logistics War Room",
            "budget_ceiling": 2000000, "currency": "USD",
            "destination": "Nairobi ICD", "delivery_terms": "CIF Mombasa",
            "closing_at": closing, "status": "Published",
            "created_by": users["Procurement Officer"],
        },
    )
    if created:
        tender.spec_lines.create(item="Steel coil - cold rolled", quantity=100, unit="tonnes",
                                 technical_spec="Cold-rolled, 1.2mm, EN 10130.", required_date="2027-03-01")
        tender.spec_lines.create(item="Pneumatic tyre - radial", quantity=2000, unit="pieces",
                                 technical_spec="Radial, size 11R22.5.", required_date="2027-03-01")
        tender.criteria.create(name="Technical compliance", kind="technical", weight=40)
        tender.criteria.create(name="Benchmark", kind="benchmark", weight=20)
        tender.criteria.create(name="Price", kind="price", weight=25)
        tender.criteria.create(name="Delivery", kind="delivery", weight=15)

    # 5. Bids ----------------------------------------------------------------
    from procurement.models import Bid, BidLine
    spec_lines = list(tender.spec_lines.all())
    for sup, prices in ((supplier_a, [1280, 95]), (supplier_b, [1320, 102])):
        bid, created = Bid.objects.get_or_create(
            tender=tender, supplier=sup,
            defaults={"lead_days": 30, "transport": "Sea freight, 2 x 40HC",
                      "insurance": "Institute Cargo Clauses (A)"},
        )
        if created:
            for line, price in zip(spec_lines, prices):
                BidLine.objects.create(bid=bid, spec_line=line, unit_price=price, marked_met=True)
        bid.total_price = sum((l.unit_price * l.spec_line.quantity for l in bid.lines.all()), 0)
        bid.save(update_fields=["total_price"])

    # 6. Compliance checks pass ------------------------------------------------
    from procurement import services as procurement_services
    for sup in (supplier_a, supplier_b):
        procurement_services.vet_supplier(supplier=sup, tender=tender)

    # 7. Blind scores ----------------------------------------------------------
    from procurement.models import Criterion
    from scoring.models import Score
    evaluator = users["Evaluator"]
    for bid in Bid.objects.filter(tender=tender):
        for criterion in tender.criteria.all():
            value = 80 if criterion.kind in ("technical", "benchmark", "delivery") else 70
            Score.objects.get_or_create(
                bid=bid, criterion=criterion, evaluator=evaluator, defaults={"value": value},
            )

    # 8. Benchmark, rank, gate --------------------------------------------------
    from gate import services as gate_services
    from scoring import services as scoring_services
    scoring_services.benchmark(tender)
    result = scoring_services.rank_bids(tender, actor=users["Procurement Officer"])
    if result:
        rec = gate_services.create_recommendation(
            rec_type="award",
            option={
                "supplier": result["draft"]["top_supplier"],
                "runner_up": result["draft"]["runner_up"],
                "rationale": result["draft"]["rationale"],
            },
            evidence={"rankings": [{"bid_id": b.id, "total": float(t)}
                                   for b, _p, _b, _pr, _d, t in result["rankings"]]},
            tender=tender,
        )
        gate_services.run_gate(rec, answer_fn=_rebut)

    # 9. Approve award, contract, LPO, shipment ---------------------------------
    gate_services.decide_award(users["Approving Authority"], rec, "approve")
    from contracts import services as contract_services
    negotiation = contract_services.open_negotiation(officer=users["Procurement Officer"], recommendation=rec)
    contract = contract_services.finalise_contract(
        officer=users["Procurement Officer"], negotiation=negotiation,
        value=2000000, currency="USD", expires_on=timezone.now().date() + timedelta(days=180),
    )
    contract.status = "Active"
    contract.save(update_fields=["status"])
    lpo = contract_services.request_lpo(
        officer=users["Procurement Officer"], contract=contract,
        lines=[{"spec_line_id": sl.id, "quantity": sl.quantity, "agreed_price": price}
               for sl, price in zip(spec_lines, [1280, 95])],
    )

    from recovery import services as recovery_services
    shipment = recovery_services.link_shipment(
        operator=users["Logistics Operator"], lpo=lpo,
        vessel="MV EASTWIND", voyage="014E", carrier="Oceanic Freight Ltd",
        original_eta=timezone.now() - timedelta(hours=50),
        current_eta=timezone.now() + timedelta(hours=30),
        free_time_days=4,
        containers=[{"number": "OCLU1000001", "size": "40HC", "type": "dry"},
                    {"number": "OCLU1000002", "size": "40", "type": "dry"}],
    )

    # 10. Raise and recover an incident -----------------------------------------
    raised = recovery_services.run_detector("vessel_delay_01.json")
    for incident in raised:
        recovery_services.recover(incident)


def _rebut(flaw, round_no):
    return "rebut", f"Rebuttal to {flaw.category}: supported by the recorded evidence.", None
