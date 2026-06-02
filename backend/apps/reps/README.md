# `reps` — Real Estate Platform Suite (Frappe app)

A **headless** ERPNext/Frappe custom app. It is never used through the Frappe
Desk; it exposes whitelisted methods consumed by the platform BFF + frontend.

## Layout

```
reps/
├── core/          PURE domain logic — no `frappe` import, unit-tested
│   ├── money.py            exact integer-minor-unit money (PKR/AED)
│   ├── dates.py            installment due-date arithmetic
│   ├── payment_schedule.py the installment engine (reconciles to net)
│   ├── collection.py       payment allocation across installments
│   ├── notices.py          demand → reminder → final ladder
│   └── localization.py     CNIC / Emirates ID / TRN / RTL
├── api/           Whitelisted endpoints — thin Frappe glue
│   └── bookings.py         preview / create_booking / record_payment / statement
├── real_estate/   DocType definitions (Booking, Payment Schedule Item, …)
└── hooks.py       app metadata + scheduler events
```

## Design rule

`reps.core` is the single source of truth for all financial logic and imports
**no Frappe**. This keeps it authoritative, reusable by the frontend preview
path, and testable without a running site. Frappe-dependent code imports
`frappe` lazily inside functions in `reps.api`.

## Tests

```bash
cd backend/apps/reps
python3 -m unittest discover -s tests -t .
```

No site, database, or network required — the suite exercises `reps.core`
directly (79 tests).

## Installing into a bench (for the persistence + GL layer)

```bash
# on a Frappe v15+ bench
bench get-app reps /path/to/backend/apps/reps
bench --site <tenant-site> install-app reps
```

Per ADR-0002 each tenant is its own site, so `install-app` runs per tenant site.
