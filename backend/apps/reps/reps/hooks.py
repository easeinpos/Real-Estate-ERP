"""Frappe app hooks for `reps`.

This module is plain configuration data (Frappe reads these module-level names);
it deliberately does not import Frappe at top level. The whitelisted endpoints
the BFF calls live in :mod:`reps.api`.
"""

app_name = "reps"
app_title = "Real Estate Platform Suite"
app_publisher = "REPS"
app_description = "Headless multi-tenant real-estate ERP on ERPNext"
app_email = "ops@reps.example"
app_license = "proprietary"

# Modules shipped by this app (see reps/modules.txt).
# DocType controllers live under reps/<module_snake>/doctype/<doctype>/.

# --- Scheduler: drive the notice ladder off each booking's schedule (§6) ----
# `reps.api.notices.run_due_notices` is expected to evaluate active bookings via
# reps.core.notices.evaluate(...) and dispatch any due notice (deduplicated
# against those already sent) through the notification gateway.
scheduler_events = {
    "daily": [
        "reps.api.notices.run_due_notices",
    ],
}

# --- Methods the BFF is permitted to call (whitelisting is per-function via
# @frappe.whitelist() in reps.api; listed here for discoverability) -----------
override_whitelisted_methods = {}

# Documents whose changes must be audited (financial / contractual records).
# Wired to Frappe's versioning + a custom audit log in a later increment.
