# Architecture

This project implements a twelve-process system. The table below maps each
process to its Django app and summarises what it does and whether it calls a
language model.

## Processes (P1–P12)

| Process | App | What it does | Model calls |
|---|---|---|---|
| P1 Access and roles | `accounts` | Login, lockout after five failures, idle timeout, server-side role check on every request | None |
| P2 Tenders and vetting | `procurement` | Tender + locked specification, supplier registration and documents, the compliance agent, confirmations and overrides | Compliance agent |
| P3 Benchmark and scoring | `scoring` | Reference prices, benchmark index, blind scoring, value-for-money ranking, award draft | Market research + coordinating agents |
| P4 Shipment monitoring | `recovery` | LPO-to-shipment links, scenario files, raise/merge incidents | None (plain code) |
| P5 Recovery options | `recovery` | Tariff pricing, option collection and ranking | Coordinating + proposing agents |
| P6 Adversarial review gate | `gate` | Review input builder, two rounds, fail-closed | Review agent |
| P7 Human approval | `gate` | Cleared-only approval, separation of duties, reject/return reasons | None |
| P8 Negotiation and LPO | `contracts` | Negotiated-term history, contract, numbered LPO with value cap, alerts | Negotiation agent |
| P9 Goods acceptance | `delivery` | Receipt against LPO, inspection report, loss incidents | None |
| P10 Invoices and payment | `payments` | Duplicate check, three-way match, voucher cap, second-person approval | None |
| P11 Decision log | `audit` | Append-only hash-chained log, integrity check, trails, exports | None |
| P12 Evaluation runner | `evaluation` | Gate on/off runs in a sandbox, panel rankings, CSV export | None of its own |

## Design rules that apply everywhere

- **No agent approves anything.** An award, a recovery option, an LPO and a
  payment each need a person in the right role.
- **The gate fails closed.** If the review agent does not run, or its answer cannot
  be parsed, approval stays blocked.
- **The decision log is append-only and written through one module.** Nothing else
  touches its tables.
- **Agents return JSON in a fixed schema**, and the system checks it before using it;
  output that fails the check counts as a failed call.
- **When the system cannot price something or find a reference, it says so and does
  not estimate.**

## Data model

The entity groups and their owning apps:

| Group | Tables | App |
|---|---|---|
| Tendering | Tender, SpecLine, Criterion | `procurement` |
| Suppliers and bids | Supplier, SupplierDocument, ComplianceCheck, Bid, BidLine | `procurement` |
| Pricing and scoring | ReferencePrice, BenchmarkResult, Score, Ranking | `scoring` |
| Recommendations | Recommendation, Flaw, FlawResponse | `gate` |
| Contracts | Negotiation, NegotiatedTerm, Contract, LPO, LPOLine | `contracts` |
| Shipping and recovery | Shipment, Container, Incident, IncidentShipment, Tariff, TariffLine, ExposureCalc | `recovery` |
| Delivery and payment | Delivery, InspectionReport, LossIncident, Invoice, PaymentVoucher, Payment | `delivery`, `payments` |
| Log, users and evaluation | User, DecisionLogEntry, AgentCall, EvaluationRun, PanelRanking | `accounts`, `audit`, `evaluation` |

All foreign keys use on-delete protect; money is stored as decimals with a currency
code; dates and times are stored in UTC and shown in East Africa Time.

## Reference data

`data/` holds version-controlled files (tariff, scenarios, reference prices) that
are loaded once and read-only once an evaluation run starts. The data is synthetic
and clearly labelled as such.
