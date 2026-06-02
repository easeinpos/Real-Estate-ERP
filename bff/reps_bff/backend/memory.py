"""In-memory backend with per-tenant isolated stores.

Used for local/dev/CI and to run the platform without ERPNext. Each tenant's
data lives in its own :class:`_TenantStore`; a :class:`MemoryTenantScope` holds
a single store and exposes no way to reach another tenant — so isolation is a
structural property, not a per-query filter that could be forgotten.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Optional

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


@dataclass
class _TenantStore:
    users: dict[str, User] = field(default_factory=dict)
    projects: dict[str, Project] = field(default_factory=dict)
    units: dict[str, Unit] = field(default_factory=dict)
    customers: dict[str, Customer] = field(default_factory=dict)
    bookings: dict[str, Booking] = field(default_factory=dict)
    counters: dict[str, int] = field(default_factory=dict)


class MemoryTenantScope(TenantScope):
    def __init__(self, tenant_id: str, store: _TenantStore, lock: threading.RLock) -> None:
        self.tenant_id = tenant_id
        self._s = store
        self._lock = lock

    # ----- users ------------------------------------------------------
    def get_user(self, username: str) -> Optional[User]:
        return self._s.users.get(username)

    def list_users(self) -> list[User]:
        return list(self._s.users.values())

    def add_user(self, user: User) -> User:
        assert user.tenant_id == self.tenant_id
        self._s.users[user.username] = user
        return user

    # ----- projects ---------------------------------------------------
    def create_project(self, project: Project) -> Project:
        assert project.tenant_id == self.tenant_id
        self._s.projects[project.id] = project
        return project

    def get_project(self, pid: str) -> Optional[Project]:
        return self._s.projects.get(pid)

    def list_projects(self) -> list[Project]:
        return list(self._s.projects.values())

    # ----- units ------------------------------------------------------
    def create_unit(self, unit: Unit) -> Unit:
        assert unit.tenant_id == self.tenant_id
        self._s.units[unit.id] = unit
        return unit

    def get_unit(self, uid: str) -> Optional[Unit]:
        return self._s.units.get(uid)

    def list_units(self, project_id: str | None = None) -> list[Unit]:
        units = list(self._s.units.values())
        if project_id:
            units = [u for u in units if u.project_id == project_id]
        return units

    def update_unit(self, unit: Unit) -> Unit:
        assert unit.tenant_id == self.tenant_id
        self._s.units[unit.id] = unit
        return unit

    # ----- customers --------------------------------------------------
    def create_customer(self, customer: Customer) -> Customer:
        assert customer.tenant_id == self.tenant_id
        self._s.customers[customer.id] = customer
        return customer

    def get_customer(self, cid: str) -> Optional[Customer]:
        return self._s.customers.get(cid)

    def list_customers(self) -> list[Customer]:
        return list(self._s.customers.values())

    # ----- bookings ---------------------------------------------------
    def create_booking(self, booking: Booking) -> Booking:
        assert booking.tenant_id == self.tenant_id
        self._s.bookings[booking.id] = booking
        return booking

    def get_booking(self, bid: str) -> Optional[Booking]:
        return self._s.bookings.get(bid)

    def list_bookings(self) -> list[Booking]:
        return list(self._s.bookings.values())

    def list_bookings_for_customer(self, customer_id: str) -> list[Booking]:
        return [b for b in self._s.bookings.values() if b.customer_id == customer_id]

    def update_booking(self, booking: Booking) -> Booking:
        assert booking.tenant_id == self.tenant_id
        self._s.bookings[booking.id] = booking
        return booking

    # ----- ids --------------------------------------------------------
    def next_id(self, kind: str) -> str:
        with self._lock:
            n = self._s.counters.get(kind, 0) + 1
            self._s.counters[kind] = n
        return f"{kind}-{n:04d}"


class InMemoryBackend(RepsBackend):
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._tenants: dict[str, Tenant] = {}
        self._stores: dict[str, _TenantStore] = {}
        self._platform_users: dict[str, User] = {}
        self._plans: dict[str, Plan] = {}
        self._invoices: dict[str, TenantInvoice] = {}

    # ----- tenants ----------------------------------------------------
    def add_tenant(self, tenant: Tenant) -> Tenant:
        with self._lock:
            self._tenants[tenant.id] = tenant
            self._stores.setdefault(tenant.id, _TenantStore())
        return tenant

    def get_tenant(self, tenant_id: str) -> Optional[Tenant]:
        return self._tenants.get(tenant_id)

    def list_tenants(self) -> list[Tenant]:
        return list(self._tenants.values())

    def set_tenant_status(self, tenant_id: str, status: str) -> Tenant:
        t = self._tenants[tenant_id]
        t.status = status
        return t

    # ----- the only door into tenant data -----------------------------
    def scope(self, tenant_id: str) -> MemoryTenantScope:
        if tenant_id not in self._stores:
            raise KeyError(f"Unknown tenant: {tenant_id}")
        return MemoryTenantScope(tenant_id, self._stores[tenant_id], self._lock)

    # ----- platform users ---------------------------------------------
    def add_platform_user(self, user: User) -> User:
        self._platform_users[user.username] = user
        return user

    def get_platform_user(self, username: str) -> Optional[User]:
        return self._platform_users.get(username)

    # ----- billing ----------------------------------------------------
    def add_plan(self, plan: Plan) -> Plan:
        self._plans[plan.id] = plan
        return plan

    def list_plans(self) -> list[Plan]:
        return list(self._plans.values())

    def get_plan(self, plan_id: str) -> Optional[Plan]:
        return self._plans.get(plan_id)

    def add_invoice(self, invoice: TenantInvoice) -> TenantInvoice:
        self._invoices[invoice.id] = invoice
        return invoice

    def list_invoices(self) -> list[TenantInvoice]:
        return list(self._invoices.values())
