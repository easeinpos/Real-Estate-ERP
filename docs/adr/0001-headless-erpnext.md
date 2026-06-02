# ADR-0001: ERPNext as a headless backend

- **Status:** Accepted
- **Context:** Brief §2.1 mandates ERPNext (Frappe) as the accounting + data
  engine, used fully headless — end users must never see or log into the Frappe
  Desk UI.

## Decision

Use ERPNext v15+ as the system of record and accounting engine, exposed
**exclusively** through our own frontend via a BFF. No end user ever receives a
Desk URL, session, or page. Custom functionality ships as a Frappe app (`reps`)
of custom DocTypes + **whitelisted** server methods; the BFF is the only client.

## Rationale

- ERPNext already provides a battle-tested double-entry GL, Payment/Journal
  Entries, inventory, purchasing and HR — rebuilding these would be reckless.
- A whitelisted method surface lets us expose exactly the operations we want,
  with our own validation, and nothing else.
- Keeping Frappe invisible lets us deliver the clean, modern, sidebar-driven UX
  the brief targets, fully branded per tenant.

## Consequences

- We must build and maintain a complete UI for **every** workflow — there is no
  fallback to the Desk. The BFF + frontend are therefore first-class, large
  deliverables.
- Upgrades to ERPNext must preserve our whitelisted method contract; we version
  it at the BFF boundary.
- Direct Frappe REST with elevated rights is forbidden from the SPA; all access
  is mediated (see ADR-0002 and `docs/architecture.md`).
