# REPS BFF — the gateway the frontend talks to

A dependency-free (stdlib-only) Python gateway between the custom SPA and the
backend. It is the **single mediated door** to tenant data: the SPA never calls
ERPNext/Frappe directly. Every API request flows through one pipeline —
**authenticate → rate-limit → resolve tenant → authorize (RBAC) → invoke →
audit** — implemented once in `reps_bff/app.py`.

## Run

```bash
cd bff && python3 -m reps_bff        # http://127.0.0.1:8080 (serves the SPA too)
# env: REPS_HOST, REPS_PORT, REPS_PBKDF2_ROUNDS
```

## Test

```bash
cd bff && REPS_PBKDF2_ROUNDS=1 python3 -m unittest discover -s tests -t .
```

The suite drives the dispatcher directly (no sockets). Highlights:
`test_tenant_isolation.py` (acceptance §12), `test_rbac.py`, `test_documents.py`,
`test_billing_admin.py`.

## How it fits together

```
SPA (frontend/) ──HTTPS/JSON──► BFF (this) ──► RepsBackend
                                  │                ├─ InMemoryBackend  (dev/CI)
                                  │                └─ FrappeBackend    (prod: 1 site/tenant)
                                  └── reuses reps.core engine (money, schedule, notices)
```

- **`backend/`** — the pluggable store. `memory.py` gives each tenant an isolated
  store (isolation is structural — a `TenantScope` can't address another tenant).
  `frappe.py` is the production adapter to headless ERPNext.
- **`services/`** — orchestration. `bookings.py` maps stored bookings to the
  `reps.core` engine for previews, payments, statements, collection. `platform.py`
  is super-admin + SaaS billing.
- **`documents/`** — branded, localized, RTL HTML for the Payment Schedule,
  Booking Form (office/client + T&C), Statement and e-Receipt.
- **`auth · rbac · audit · ratelimit`** — cross-cutting security, applied by the
  dispatcher from each route's declared policy.

## Why stdlib-only

So it runs anywhere with zero install, stays a thin gateway, and — most
importantly — **reuses the exact `reps.core` engine** rather than re-deriving
money math in another language (ADR-0003). The same code that previews a
schedule in the browser persists it in ERPNext.
