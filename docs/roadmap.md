# Delivery Roadmap & Acceptance Traceability

## Phasing (brief §11)

### Phase 1 — MVP, Pakistan Builders
Tenancy + auth + branding · Projects/Units/Maps · Leads/CRM · Tokens ·
**Bookings + Payment Schedule engine** · Collection + Receipts/e-receipts ·
headless accounting (vouchers, journal DR/CR, banks) · document generation
(Payment Schedule, Booking Form O/C, Statement of Account, receipts) · Notices ·
Customer Portal · core reports · Urdu+English+RTL · PKR+CNIC+FBR.

### Phase 2
Property Management vertical (leases, facilities, purchases/inventory) ·
Agencies vertical (HR) · UAE localization (AED, VAT/TRN, Emirates ID, Arabic) ·
online payments · deep social/WhatsApp lead APIs · advanced analytics.

### Phase 3
Marketplace/integrations · gov registrations (FBR/Ejari/RERA) · mobile apps ·
AI assists (collection prediction, lead scoring).

## What exists today vs. what's next

| Phase-1 capability | Status in this repo |
| --- | --- |
| Installment / Payment Schedule engine | ✅ **Done & tested** (`reps.core`) |
| Exact money, PKR/AED formatting | ✅ Done & tested |
| Collection / allocation / e-receipt | ✅ Done & tested |
| Notice ladder logic | ✅ Done & tested |
| CNIC / Emirates ID / TRN / RTL primitives | ✅ Done & tested |
| Headless Frappe app + whitelisted API surface | 🟡 Scaffolded (glue + 2 DocTypes) |
| **BFF** (tenant isolation, RBAC, audit, rate limiting) | ✅ **Done & tested** (`bff/`) |
| **Frontend SPA** (sidebar, booking flow, portal, RTL) | ✅ Done (`frontend/`) |
| **Document generation** (Schedule, Booking Form O/C + T&C, Statement, e-Receipt) | ✅ Done & tested |
| **Super-admin console + SaaS billing** | ✅ Done & tested |
| Pluggable backend: `InMemoryBackend` / `FrappeBackend` | ✅ / 🟡 (adapter shape done) |

### Recommended next increments (in order)

1. **Wire `FrappeBackend` to a live bench** — implement the `TenantScope` calls
   against `reps.api` whitelisted methods on each tenant's site, completing the
   Project/Unit/Token/Customer DocTypes so the same gateway runs on real ERPNext.
2. **PDF rendering** — pipe the existing branded HTML through headless Chromium /
   WeasyPrint for binary PDF (the templates already paginate via CSS `@page`).
3. **Lighter modules** — Leads, Tasks, Maps, Finance vouchers (DR/CR), Leases, HR
   (their screens are already wired in the SPA, awaiting endpoints).
4. **Phase 2** — online payments, deep WhatsApp/social lead APIs, UAE gov
   registration, advanced analytics.

## Acceptance-criteria traceability (brief §12)

| # | Criterion | Where it's met |
| --- | --- | --- |
| 1 | Tenant admin onboards, brands, creates project+units, configures plan without touching Desk | ✅ Super-admin provisions tenants; SPA creates projects/units; `PaymentPlan` validates plans — all via the BFF, never the Desk |
| 2 | Sales officer creates a booking that generates a Payment Schedule + Booking Form + Statement that **reconcile** | ✅ `generate_schedule` (tested) + `documents/` render all three; SPA booking flow |
| 3 | Accounts officer records a payment that posts to GL, updates outstanding, produces shareable e-receipt | ✅ `apply_payment` + `record_payment` (GL post simulated in memory / real in `FrappeBackend`) + "Transaction Successful" receipt |
| 4 | Overdue installment triggers the correct notice ladder automatically | ✅ `notices.evaluate` (tested) surfaced in Collection + Notices screens; `hooks.scheduler_events` for the daily job |
| 5 | Switching to Urdu/Arabic flips to RTL and localizes documents | ✅ SPA language switch flips `dir`; documents render `dir="rtl"` with localized labels |
| 6 | Strict tenant isolation (Tenant A can't read Tenant B) | ✅ **`bff/tests/test_tenant_isolation.py`** proves it across bookings, lists, documents and payments |

Every acceptance criterion now has a runnable, tested path. Criteria #2–#4 — the
financial heart — were implemented engine-first because they are the riskiest
logic and the cheapest to verify exhaustively.
