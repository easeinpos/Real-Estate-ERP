"""Headless API surface for the custom frontend (via the BFF).

Everything here is the **thin glue** between the pure engine in
:mod:`reps.core` and Frappe/ERPNext persistence + GL posting. These functions
are the only sanctioned way the SPA reaches ERPNext data; the Frappe Desk UI is
never exposed to end users (brief §2.1).

Modules import :mod:`frappe` lazily *inside* functions so that importing
``reps.api`` for documentation/tooling does not require a running site, and so
the core test-suite stays Frappe-free.
"""
