# Logistics War Room

A multi-agent **procurement and disruption-recovery** web application with a
**mandatory adversarial review gate** and an **append-only, hash-chained
decision log**.

The system prepares two kinds of recommendation for a person — *which supplier
should win a tender*, and *how to recover when a shipment is delayed* — and no
recommendation reaches a human approver until a dedicated review agent has had a
chance to challenge it. Every proposal, challenge, response and human decision is
written to a permanent decision log that can be verified for tampering.

---

## The two subsystems, one gate, one log

**Procurement** — one purchase, from tender to payment:

1. A Procurement Officer records a tender (specification, budget, weighted criteria,
   the four mandatory eligibility checks) and publishes it, which locks the spec.
2. Suppliers register, upload documents and submit one bid each before the closing time.
3. A **compliance agent** reads the documents and marks each check *Pass / Fail /
   Needs human check*, quoting the passage it relied on; an override needs a reason.
4. A **market research agent** supplies reference price ranges and the system computes
   a benchmark index; evaluators score bids blind; the system combines technical,
   benchmark, price and delivery into a value-for-money ranking.
5. A **coordinating agent** drafts the award recommendation, which goes through the
   adversarial gate and then to the Approving Authority.
6. Negotiation, contract, a numbered **LPO**, goods acceptance and inspection, and a
   **three-way match** before payment (recorded, never sent to a bank).

**Disruption recovery** — when a sea shipment runs late:

1. A Logistics Operator links an LPO to a shipment.
2. A **detector** (plain code, no model call) reads scenario files and raises an
   incident when an ETA slip or anchor wait passes its threshold.
3. A coordinating agent picks the proposing agents the case needs; each proposes an
   option (reroute / expedite / hold / absorb) with evidence.
4. Each option is priced from one carrier's **published tariff** — demurrage and
   detention, with the calculation steps kept. If no tariff line applies, the option
   is marked **Unpriced** and never estimated.
5. The leading option goes through the **same gate** and then to the Logistics Operator.

---

## The adversarial review gate

The review agent sees **only the leading option and its evidence** — never the
reasoning that produced it. It looks for a flaw against a fixed category list for
the decision type. The proposing side must *accept and revise*, *rebut with
evidence*, or *escalate*; there are at most two rounds. The gate **fails closed**:
if the review call cannot produce a usable answer, approval stays blocked.

## The decision log

Append-only and hash-chained: each entry holds the previous entry's hash, so a
changed or removed entry is found by the integrity check. Only one module writes
it, and there is no edit or delete path. The Auditor can read the full trail for
any tender or incident, see a plain-language summary, and export it as CSV.

## Evaluation mode

A researcher can run any case **twice** — once with the gate on and once with it
off — inside a sandbox, capture what the person would have been shown, and record
expert panel rankings (identified only by reviewer code). Results export as CSV:
how often the gate changed the recommendation, and how often its flaws were judged
genuine.

---

## Roles

Administrator · Procurement Officer · Evaluator · Approving Authority ·
Finance Officer · Receiving Officer · Logistics Operator · Auditor · Supplier ·
Expert Panelist

Role checks run on the server for every page and action; the side menu shows only
what a role may use.

---

## Tech stack

- **Django 5.2 LTS**, Python 3.12
- **SQLite** for development/evaluation; **PostgreSQL** for deployment (set `DATABASE_URL`)
- **Redis + Celery** for background tasks (async evaluation runs and the review gate)
- **Bootstrap 5** + **HTMX** for a server-rendered, progressively enhanced interface
- **Docker Compose** for consistent development and deployment
- A model client that records the model name, prompt version and settings for every
  language-model call

---

## Quick start

```bash
# 1. Create and activate a virtual environment, then install
python -m venv .venv
# Windows:  .venv\Scripts\activate     Linux/macOS:  source .venv/bin/activate
pip install -r requirements.txt

# 2. Migrate
python manage.py migrate

# 3. (Optional) load reference data and seed a full demo
python manage.py load_reference_data
python manage.py seed_demo

# 4. Run
python manage.py runserver
```

The demo seed creates one user per role; sign in with any username below and the
password **`demo-pass-123`**:

`admin` · `procurement` · `evaluator` · `approver` · `finance` · `receiving` ·
`logistics` · `auditor` · `supplier` · `panelist`

Run the tests with `python manage.py test`.

---

## Running with Docker

```bash
# Build and start the full stack: PostgreSQL + Redis + web + Celery worker
docker compose up --build

# In another terminal, load reference data and seed a demo
docker compose exec web python manage.py load_reference_data
docker compose exec web python manage.py seed_demo
```

The web service runs migrations on start and serves with Gunicorn at
http://localhost:8000; a Celery worker runs alongside it. The Compose file wires
PostgreSQL and Redis for you. Change the demo database credentials in
`docker-compose.yml` if needed.

### PostgreSQL

SQLite is the zero-config default. To use PostgreSQL, point the app at a database
URL — either in `docker-compose.yml` (already done) or in your environment:

```bash
export DATABASE_URL=postgresql://user:pass@host:5432/logistics_war_room
python manage.py migrate
```

Every query goes through the ORM, so nothing else changes. Set `DATABASE_SSL=1`
for a host that requires SSL.

---

## Language-model configuration

The agent layer calls a language model through one client. Set these environment
variables (or put them in `.env`, see `.env.example`):

| Variable | Purpose |
|---|---|
| `MODEL_API_KEY` | API key for the model endpoint (never committed) |
| `MODEL_BASE_URL` | OpenAI-compatible base URL (default `https://api.openai.com/v1`) |
| `MODEL_NAME` | Model id (default `gpt-4o-mini`) |

When `MODEL_API_KEY` is not set, the client runs in a clearly-labelled **offline
mode** (recorded as `model="offline"` in the audit trail) so the system remains
demonstrable end to end without an external service.

---

## Background tasks (Celery)

Long model calls run in a Celery worker instead of blocking the page:

- `evaluation.tasks.run_incident_evaluation(incident_id)` — runs a gate-on/gate-off
  evaluation for an incident.
- `gate.tasks.review_recommendation(recommendation_id)` — runs the adversarial review
  gate for a recommendation.

Start a worker with:

```bash
celery -A logistics_war_room worker --loglevel=info
```

The broker/result backend default to `redis://localhost:6379/0` (override with
`REDIS_URL` or `CELERY_BROKER_URL`). Without Redis running, tasks are simply not
dispatched — the rest of the app works unchanged.

## Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request: it starts
PostgreSQL and Redis services, installs dependencies, runs `manage.py check`,
applies migrations against PostgreSQL, and runs the test suite.

---

## Project structure

One Django app per area of the system:

| App | Area | Processes |
|---|---|---|
| `common` | Shared plumbing | model client, schema check, PDF/export builder |
| `accounts` | Access and roles | P1 |
| `procurement` | Tenders and vetting | P2 |
| `scoring` | Benchmark and scoring | P3 |
| `recovery` | Shipment monitoring + recovery options | P4, P5 |
| `gate` | Adversarial review + human approval | P6, P7 |
| `contracts` | Negotiation and LPO | P8 |
| `delivery` | Goods acceptance | P9 |
| `payments` | Invoices and payment | P10 |
| `audit` | Decision log | P11 |
| `evaluation` | Evaluation runner | P12 |
| `agents` | One module per agent role + versioned prompt files | — |

Reference data (tariff, scenarios, reference prices) lives in `data/` as
version-controlled files and is loaded once, then treated as read-only.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the process and data model.

---

## License

MIT
