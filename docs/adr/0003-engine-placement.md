# ADR-0003: Installment engine as pure, Frappe-free domain logic

- **Status:** Accepted
- **Context:** The installment / payment-schedule engine (brief §4) is the heart
  of the Builders vertical and the riskiest logic to get right (it must
  reconcile to the last paisa and match the samples exactly). It is needed both
  to **persist** schedules (in a Frappe worker) and to **preview** them
  instantly in the frontend.

## Decision

Implement all domain logic — money, dates, the schedule engine, collection
allocation, the notice ladder — in **`reps.core`, a pure-Python package with no
`frappe` import**. The Frappe-dependent glue lives separately in `reps.api` and
imports `frappe` lazily inside functions.

## Rationale

- **Single source of truth.** One implementation serves both persistence and
  the frontend preview path (via a read-only whitelisted method), avoiding a
  second, drift-prone money implementation in TypeScript.
- **Fast, dependency-free tests.** The suite runs with stdlib `unittest` — no
  site, DB, or network — so financial correctness is verifiable in
  milliseconds, locally and in CI. (79 tests today.)
- **Exactness.** Money is integer minor units; arithmetic and allocation are
  exact, so reconciliation provably holds.

## Consequences

- `reps/__init__.py` and everything under `reps/core` must never import
  `frappe`; this is enforced by the tests importing `reps.core` directly with no
  Frappe present.
- The frontend gets instant schedule previews by calling the BFF, which calls
  the read-only `preview_payment_plan` method — no business logic is duplicated
  client-side.
- If logic later needs Frappe context (e.g. tenant config), it is passed *in* as
  plain arguments rather than fetched inside `reps.core`, preserving purity.
