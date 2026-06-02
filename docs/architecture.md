# Architecture

This document captures the system shape, the hard architectural rules from the
brief, and the trade-offs we have committed to. Decisions are recorded as ADRs
under [`adr/`](adr/).

## 1. The headless-ERPNext rule (non-negotiable)

ERPNext (Frappe Framework, v15+) is the **system of record and accounting
engine**: Chart of Accounts, ledgers, Journal/Payment Entries, GL, inventory,
purchasing, HR, and persistence + permissions via custom DocTypes.

It is used **100% headless**. End users never see, log into, or touch the
Frappe **Desk** UI. Every create/read/update/delete, every workflow, report and
setting is delivered through our own frontend. ERPNext is an implementation
detail the customer is never aware of. See [ADR-0001](adr/0001-headless-erpnext.md).

```
┌──────────────────────────────┐
│  Custom Frontend SPA          │   Next.js / React / Tailwind, PWA, RTL
│  (the ONLY UI users ever see) │   English / Urdu / Arabic
└───────────────┬──────────────┘
                │  typed HTTPS (JSON), session cookie / token
┌───────────────▼──────────────┐
│  BFF / API Gateway            │   AuthN, tenant resolution, RBAC,
│  (backend-for-frontend)       │   rate limiting, audit logging
└───────────────┬──────────────┘
                │  Frappe REST (/api/resource) + whitelisted RPC (/api/method)
┌───────────────▼──────────────┐
│  ERPNext / Frappe             │   Accounting + data engine (HEADLESS)
│  ├─ ERPNext doctypes (Customer, Payment Entry, Journal Entry, Item, …)      │
│  ├─ Custom app `reps`         │   ── domain DocTypes + whitelisted methods
│  │   ├─ reps.core  (pure)     │      installment engine, money, localization
│  │   └─ reps.api   (glue)     │      thin wrappers → persistence + GL
│  └─ background jobs / webhooks│   notices, reminders, rendering, notifications
└───────────────┬──────────────┘
                │
        ┌───────▼────────┐   ┌─────────────────────┐
        │ Document service│   │ Notification gateway │  email / SMS / WhatsApp
        │ (PDF templating)│   │ (pluggable providers)│
        └─────────────────┘   └─────────────────────┘
```

### Why a BFF and not direct Frappe calls

The SPA must **never** call raw Frappe endpoints with elevated rights. The BFF:

- authenticates users and maps them to the correct tenant (site / company scope);
- wraps Frappe REST + whitelisted methods behind a typed, versioned contract;
- enforces tenant isolation, role checks, rate limiting and audit logging in one
  choke point;
- shapes responses for the UI and document engine, hiding all Frappe-isms.

## 2. Where domain logic lives (and why)

The authoritative installment / payment-schedule logic lives in **`reps.core`,
a pure-Python package with no Frappe import**. See
[ADR-0003](adr/0003-engine-placement.md).

Consequences:

- **One source of truth.** The same code computes the schedule whether it is
  persisted by a Frappe worker or previewed instantly for the frontend (via a
  read-only whitelisted method). No duplicated money math in TypeScript.
- **Testable in milliseconds.** The 79-test suite runs with stdlib `unittest`,
  no site, no database, no network — so financial correctness is continuously
  verifiable in CI and locally.
- **Exact arithmetic.** Money is integer minor units (paisa/fils); there is no
  binary float in any installment, allocation or total.

`reps.api` is the thin glue that maps engine output onto Frappe DocTypes and
posts to the GL. It imports `frappe` lazily, inside functions, so importing the
module for tooling/docs never requires a running site.

**Implementation note — the BFF (`bff/`).** The gateway is built in
dependency-free stdlib Python and **imports `reps.core` directly**, so the
browser's instant schedule preview and the server's authoritative persistence
run the *same* code (no second money implementation). It talks to a pluggable
`RepsBackend`: `InMemoryBackend` for local/CI (which makes the whole platform —
and the tenant-isolation tests — runnable without ERPNext) and `FrappeBackend`
for production (one Frappe site per tenant, ADR-0002). The diagram's "BFF" box is
this service; choosing stdlib Python over a Node/TS gateway kept the engine
single-sourced and the system runnable in one process for verification. The
custom SPA (`frontend/`) is a no-build static app served by the BFF.

## 3. Multi-tenancy

**Chosen model: Frappe multi-site (one site per tenant).** See
[ADR-0002](adr/0002-multi-tenancy.md) for the full trade-off analysis.

| | Multi-site (chosen) | Single-site, company-scoped |
| --- | --- | --- |
| Isolation | Hard — separate DB + files per tenant | Soft — row-level / permission filters |
| Blast radius of a bug | One tenant | Potentially all tenants |
| Per-tenant cost | Higher (site overhead) | Lower |
| Noisy-neighbour control | Strong | Weak |
| Custom branding / templates | Trivially per-site | Needs tenant_id everywhere |

We accept the higher per-tenant overhead in exchange for **hard data isolation**
— the strongest answer to acceptance criterion §12 ("Tenant A cannot read Tenant
B data through any endpoint"). The BFF resolves the tenant from the
authenticated session and routes to that tenant's Frappe site; it can never
address another tenant's site. Each tenant gets its own branding, company / bank
accounts, projects, users and document templates.

**Subscription tiering.** A tenant subscribes to one or more verticals
(Builders / Agencies / Property). The enabled set drives which modules appear in
the sidebar. A platform-operator **super-admin console** provisions / suspends
tenants, sets plans, monitors usage, and pushes template/feature updates; a
billing module invoices tenants (plans, seats, usage).

## 4. Localization (first-class)

- **Languages:** English, Urdu, Arabic, with full **RTL** layout for Urdu/Arabic.
  All UI strings, document templates, emails/SMS and number/date formats are
  localizable. `reps.core.localization.is_rtl()` and locale-overridable
  formatting (`Money.format(thousands=…, decimal_point=…)`) are the primitives.
- **Currency:** PKR and AED, per-tenant default, reference-accurate formatting.
- **Tax & compliance:** Pakistan FBR fields (withholding/advance tax, FBR
  settlement workflow), CNIC capture/validation; UAE VAT (5%), TRN, Emirates ID
  (Luhn-validated), RERA/Ejari rental fields (gov integration is Phase 2).
- **Identity documents** are validated/formatted at the domain boundary to
  protect PII and match the reference document layouts.

## 5. Accounting integration (headless ERPNext, brief §7)

Domain events map onto ERPNext accounting documents:

| Domain event | ERPNext document |
| --- | --- |
| Receipt / Payment Voucher | **Payment Entry** |
| Journal / Clearing Voucher | **Journal Entry** (explicit DR/CR lines, project as cost-center / accounting dimension) |
| Booking / sale | Sales Invoice / Sales Order, or custom installment revenue recognition |
| Purchase / bill | Purchase Order / Purchase Invoice / Payment Entry |

- Chart of Accounts, bank list, cheque registers, reconciliation and FBR
  settlement are all surfaced **through our UI**, never the Desk.
- All postings are auditable and reversible **only** via approved adjustment
  entries (maker-checker).
- Multi-bank with IBANs (PK: Meezan, Bank Al Habib, Faysal; UAE: AED IBANs).

## 6. Cross-cutting non-functionals

- **RBAC** with granular module + record-level permissions mapped onto Frappe
  roles; record scoping by **project** and **tenant** is mandatory.
- **Audit trail** for all financial and contractual records.
- **Maker-checker** approvals on discounts, refunds, cancellations, journal
  postings.
- **Notifications** via a pluggable provider abstraction: in-app, email, SMS,
  WhatsApp (heavily used in PK/UAE).
- **Security:** encryption in transit/at rest, tenant-isolation tests, PII
  protection for CNIC/Emirates ID, configurable data residency.
- **Observability:** logging, metrics, error tracking; performance budgets for
  list views and PDF generation.

## 7. Async & events

Frappe background jobs + webhooks drive notice generation, payment-reminder
schedules, document rendering and notifications. The notice ladder logic
(`reps.core.notices`) is pure; a scheduled job evaluates each active booking's
schedule and dispatches due notices, deduplicating against those already sent.
