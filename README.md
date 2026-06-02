# REPS — Real Estate Platform Suite

A multi-tenant SaaS ERP for the real-estate industry, serving three product
lines from one platform:

- **Builders & Developers** — off-plan / installment property sales
- **Agencies** — brokerage / lead-driven sales
- **Property Management** — rentals, leases, facilities

Designed for the **Pakistan** and **UAE** markets out of the box, with
first-class localization (English / Urdu / Arabic, PKR / AED, FBR / VAT,
CNIC / Emirates ID, RTL).

> **Architecture in one line:** ERPNext (Frappe) is the accounting + data
> engine, used **fully headless**. End users never see or log into the Frappe
> Desk — 100% of functionality is delivered through our own frontend via a
> typed BFF. See [`docs/architecture.md`](docs/architecture.md).

---

## Current status

This repository currently contains a **working, fully-tested Phase-1 core** plus
the architecture and scaffolding the rest of the build slots into. The brief is
large (a full multi-vertical SaaS ERP); this is the first vertical slice built
for depth and correctness rather than broad-but-broken breadth.

### Implemented & tested (79 unit tests, zero external dependencies)

| Area | Module | What it does |
| --- | --- | --- |
| **Money** | `reps.core.money` | Exact integer-minor-unit money (no float error), PKR/AED, reference-accurate formatting (`1,000,000.00`), exact allocation/splitting |
| **Installment engine** ⭐ | `reps.core.payment_schedule` | Generates the booking Payment Schedule from a configurable plan; **guarantees reconciliation** (net = sum of all lines); statuses + Statement-of-Account totals; approved rescheduling |
| **Collection** | `reps.core.collection` | Payment allocation across installments (partial / advance / multi-line / targeted), overpayment credit, e-receipt breakdown |
| **Notices** | `reps.core.notices` | Demand → Reminder → Final → cancellation ladder (Pakistan 15/30-day cadence), full overdue breakdown |
| **Localization** | `reps.core.localization` | CNIC + Emirates ID (Luhn) + TRN validation/formatting, MSISDN normalization, RTL helpers |
| **Dates** | `reps.core.dates` | Month-stepping due dates with short-month clamping, reference-accurate (`10-Sep-2028`) |

The engine is verified against the exact reference booking `test-0001`
(1000 sqft commercial, standard 1,000,000 − discount 100,000 = **net 900,000**,
booking money 20,000 + **29 × 30,000** + possession 10,000).

### Scaffolded (structure + illustrative glue, needs a running site to execute)

- Headless Frappe app layout (`backend/apps/reps/`) with `hooks.py`, modules,
  and the whitelisted API surface (`reps.api.bookings`) wiring the engine to
  ERPNext persistence + GL posting.
- Two representative DocTypes (`Booking`, `Payment Schedule Item`).

### Planned (mapped in [`docs/roadmap.md`](docs/roadmap.md))

- BFF (typed API gateway, tenant isolation, RBAC, audit) — Node/TS
- Custom frontend SPA (Next.js / React / Tailwind, PWA, RTL) — the only UI users see
- Document generation service (Payment Schedule, Booking Form O/C copies,
  Statement of Account, receipts, notices) — pixel-accurate to the samples
- Remaining DocTypes, the three full sidebars, super-admin console, billing

---

## Repository layout

```
.
├── README.md
├── Makefile                      # `make test`
├── docs/
│   ├── architecture.md           # headless ERPNext, multi-tenancy, integration
│   ├── domain-model.md           # DocTypes mapping the real-estate domain (§3)
│   ├── payment-schedule-engine.md# deep dive on the installment engine (§4)
│   ├── roadmap.md                # phasing + acceptance-criteria traceability
│   └── adr/                       # architecture decision records
├── backend/
│   └── apps/
│       └── reps/                  # the headless Frappe/ERPNext custom app
│           ├── reps/
│           │   ├── core/          # PURE domain logic — no Frappe import ⭐
│           │   ├── api/           # whitelisted endpoints (thin Frappe glue)
│           │   ├── real_estate/   # DocType definitions
│           │   └── hooks.py
│           └── tests/             # stdlib unittest suite (runs anywhere)
└── frontend/                      # (Phase 2 — see roadmap)
```

The critical design choice: **all domain logic lives in `reps/core` with no
Frappe dependency**, so it is authoritative, testable in milliseconds, and
reusable by both the Frappe workers and the frontend preview path.

---

## Running the tests

No network, no `pip install`, no running ERPNext required — the core is pure
Python stdlib:

```bash
make test
# or
cd backend/apps/reps && python3 -m unittest discover -s tests -t .
```

Expected: `Ran 79 tests ... OK`.

---

## Documentation

- [`docs/architecture.md`](docs/architecture.md) — the headless-ERPNext rule,
  multi-tenancy model + trade-offs, accounting integration mapping
- [`docs/domain-model.md`](docs/domain-model.md) — the real-estate domain as
  DocTypes
- [`docs/payment-schedule-engine.md`](docs/payment-schedule-engine.md) — how the
  installment engine works, with the worked reference example
- [`docs/roadmap.md`](docs/roadmap.md) — delivery phases and how each acceptance
  criterion is (or will be) met
- [`docs/adr/`](docs/adr/) — key decisions, recorded
