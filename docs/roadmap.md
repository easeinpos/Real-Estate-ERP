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
| Exact money, PKR formatting | ✅ Done & tested |
| Collection / allocation / e-receipt data | ✅ Done & tested |
| Notice ladder logic | ✅ Done & tested |
| CNIC / Emirates ID / TRN / RTL primitives | ✅ Done & tested |
| Headless Frappe app + whitelisted API surface | 🟡 Scaffolded (glue + 2 DocTypes) |
| BFF (tenant isolation, RBAC, audit) | ⬜ Next |
| Frontend SPA (sidebar, booking flow, portal) | ⬜ Next |
| Document generation service (pixel-accurate PDFs) | ⬜ Next |
| Super-admin console + billing | ⬜ Next |

### Recommended next increments (in order)

1. **BFF skeleton** — typed contract, session→tenant resolution, one read-only
   endpoint (`POST /payment-plans/preview`) calling `reps.api.preview_payment_plan`.
   Add a tenant-isolation integration test (acceptance §12).
2. **Frappe DocTypes** — complete Project, Unit, Token, Customer extensions; wire
   `create_booking` / `record_payment` end-to-end on a real site.
3. **Document service** — render the Payment Schedule + Statement of Account from
   `schedule.to_dict()`, then the Booking Form O/C copies + T&C.
4. **Frontend** — Sales → Bookings flow + Collection + Customer Portal, RTL-ready.

## Acceptance-criteria traceability (brief §12)

| # | Criterion | Where it's met / will be met |
| --- | --- | --- |
| 1 | Tenant admin onboards, brands, creates project+units, configures plan without touching Desk | BFF + frontend (next); plan config validated by `PaymentPlan` today |
| 2 | Sales officer creates a booking that generates a Payment Schedule + Booking Form + Statement that **reconcile** | Reconciliation is **done & tested** (`generate_schedule`); documents next |
| 3 | Accounts officer records a payment that posts to GL, updates outstanding, produces shareable e-receipt | Allocation + e-receipt breakdown **done** (`apply_payment`); GL post wired in `reps.api.record_payment` |
| 4 | Overdue installment triggers the correct notice ladder automatically | Ladder logic **done & tested** (`notices.evaluate`); scheduler job next |
| 5 | Switching to Urdu/Arabic flips to RTL and localizes documents | `is_rtl()` + locale-overridable formatting **done**; UI/templates next |
| 6 | Strict tenant isolation (Tenant A can't read Tenant B) | Multi-site model chosen ([ADR-0002](adr/0002-multi-tenancy.md)); isolation test is the first BFF deliverable |

The financial heart of criteria #2–#4 — reconciliation, allocation, and the
notice ladder — is already implemented and verified, which is deliberately the
riskiest logic to get right and the cheapest to test exhaustively without a UI.
