"""Pluggable persistence/accounting backend for the BFF.

The BFF never talks to a concrete store directly; it talks to a
:class:`RepsBackend` + per-request :class:`TenantScope`. Two implementations:

* :class:`~reps_bff.backend.memory.InMemoryBackend` — isolated per-tenant stores,
  used for local/dev/CI so the whole platform runs and the tenant-isolation
  tests can prove isolation without ERPNext.
* :class:`~reps_bff.backend.frappe.FrappeBackend` — the production adapter that
  routes each tenant to its own Frappe site (ADR-0002) and posts to the ERPNext
  GL via the whitelisted methods in ``reps.api``.

Isolation is *structural*: a ``TenantScope`` is bound to one tenant id and has
no method that can reach another tenant's data.
"""

from .base import (
    Booking,
    Customer,
    Plan,
    Project,
    RepsBackend,
    Tenant,
    TenantInvoice,
    TenantScope,
    Unit,
    User,
)

__all__ = [
    "RepsBackend",
    "TenantScope",
    "Tenant",
    "User",
    "Project",
    "Unit",
    "Customer",
    "Booking",
    "Plan",
    "TenantInvoice",
]
