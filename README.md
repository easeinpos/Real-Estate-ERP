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

The platform is **runnable end-to-end today** — `make run` starts the gateway +
frontend and you can log in, brand-aware sidebar and all, create a booking that
generates a reconciled Payment Schedule, collect a payment that produces a
"Transaction Successful" e-receipt, print branded documents, and manage tenants
from the super-admin console. **127 tests pass with zero third-party
dependencies** (79 domain-engine + 48 gateway/integration, incl. the
tenant-isolation acceptance test).

### Domain engine — `reps.core` (pure Python, no Frappe)

| Module | What it does |
| --- | --- |
| **Installment engine** ⭐ `payment_schedule` | Plan → Payment Schedule; **guarantees reconciliation** (net = Σ lines); statuses + Statement totals; rescheduling |
| **Money** `money` | Exact integer-minor-unit money (no float error), PKR/AED, `1,000,000.00` formatting, exact allocation |
| **Collection** `collection` | Payment allocation (partial / advance / multi-line / targeted), overpayment credit, e-receipt breakdown |
| **Notices** `notices` | Demand → Reminder → Final → cancellation ladder (PK 15/30-day cadence) |
| **Localization** `localization` | CNIC + Emirates ID (Luhn) + TRN, MSISDN, RTL helpers |

Verified against the reference booking `test-0001` (net 900,000 = booking 20,000
+ 29 × 30,000 + possession 10,000).

### BFF gateway + SPA — `bff/` + `frontend/` (stdlib-only, runs anywhere)

| Capability | Status |
| --- | --- |
| **Multi-tenant isolation** — per-tenant scoped stores, proven by tests (§12) | ✅ |
| **Auth** (PBKDF2 + bearer sessions), **RBAC** (9 roles, granular perms), **audit trail**, **rate limiting** | ✅ |
| **Booking flow** — live schedule preview → create → collect payment → GL posting (simulated) + e-receipt | ✅ |
| **Document generation** — Payment Schedule, Booking Form (Office/Client + T&C), Statement, e-Receipt — branded, localized, **RTL** | ✅ |
| **Super-admin console** — provision/suspend tenants, plans, usage, **SaaS billing** | ✅ |
| **Customer portal** — record-scoped self-service | ✅ |
| **Pluggable backend** — `InMemoryBackend` (dev/CI) + `FrappeBackend` adapter (production headless ERPNext) | ✅ / 🟡 |

> The gateway reuses the **exact same `reps.core` engine** as the Frappe app —
> one source of truth for all money math (ADR-0003). In production the
> `FrappeBackend` adapter routes each tenant to its own ERPNext site; for local
> and CI runs the `InMemoryBackend` makes everything operational without ERPNext.

### Next (mapped in [`docs/roadmap.md`](docs/roadmap.md))

- Wire the `FrappeBackend` adapter to a live bench (complete DocTypes end-to-end).
- Remaining lighter modules (Leads, Tasks, Maps, Finance vouchers, Leases, HR).
- Online payments, deep WhatsApp/social lead APIs, gov registrations (Phase 2/3).

---

## Repository layout

```
.
├── README.md
├── Makefile                       # make run | make test
├── docs/                          # architecture, domain model, ADRs, roadmap
├── backend/apps/reps/             # headless Frappe/ERPNext custom app
│   ├── reps/
│   │   ├── core/                  # PURE domain logic — no Frappe import ⭐
│   │   ├── api/                   # whitelisted endpoints (thin Frappe glue)
│   │   ├── real_estate/           # DocType definitions
│   │   └── hooks.py
│   └── tests/                     # 79 engine tests (stdlib)
├── bff/                           # the gateway/API the SPA talks to (stdlib only)
│   ├── reps_bff/
│   │   ├── app.py                 # dispatcher: auth→ratelimit→tenant→RBAC→audit
│   │   ├── backend/               # pluggable store: memory.py + frappe.py adapter
│   │   ├── services/              # booking/collection/platform orchestration
│   │   ├── documents/             # branded, localized, RTL HTML/PDF templates
│   │   ├── api/                   # handlers + routes + sidebar
│   │   ├── auth · rbac · audit · ratelimit · tenancy
│   │   └── seed.py                # demo tenants/users/projects/units
│   └── tests/                     # 48 tests incl. test_tenant_isolation.py (§12)
└── frontend/                      # no-build SPA (index.html · app.js · styles.css)
```

The critical design choice: **all domain logic lives in `reps/core` with no
Frappe dependency** — so the Frappe workers *and* the BFF gateway share one
authoritative engine, testable in milliseconds.

---

## Running the app

No `pip install`, no `npm install`, no running ERPNext — stdlib Python only:

```bash
make run        # starts the BFF + frontend on http://127.0.0.1:8080
```

Open <http://127.0.0.1:8080> and sign in with a demo login (password
`demo1234`):

| Workspace | User | Role | Try |
| --- | --- | --- | --- |
| `gfs` | `sara` | Sales Officer | New Booking → live schedule preview → create |
| `gfs` | `ali` | Accounts Officer | open a booking → collect payment → e-receipt; print documents |
| `gfs` | `kamran` | Collection Officer | Collection aging + Notices ladder |
| `gfs` | `khalid` | Customer | the self-service Portal (own records only) |
| `gfs` | `admin` | Tenant Admin | everything above + audit trail |
| Platform | `owner` | Super Admin | provision/suspend tenants, plans, usage, billing |

Switch the top-bar language to **اردو/العربية** to flip the UI and documents to
RTL. A second tenant `skyline` (UAE / AED) demonstrates isolation + the other
market.

## Running the tests

```bash
make test       # 127 tests: 79 domain engine + 48 gateway/integration
```

Expected: two `OK` blocks. The gateway suite includes
`bff/tests/test_tenant_isolation.py` — the §12 acceptance test proving Tenant A
cannot read Tenant B's data through any endpoint.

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
