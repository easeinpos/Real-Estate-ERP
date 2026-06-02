"""Backend data models and the abstract contract.

Money is stored as integer **minor units** everywhere (consistent with
``reps.core.money``) so nothing in the persistence layer reintroduces float
error.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# --------------------------------------------------------------------------
# Platform-level entities (NOT tenant data — managed by the super-admin)
# --------------------------------------------------------------------------
@dataclass
class Plan:
    id: str
    name: str
    verticals: tuple[str, ...]      # subset of {"builders","agencies","property"}
    price_minor: int                # per period, in the platform billing currency
    currency: str
    seats: int                      # included seats
    period: str = "monthly"


@dataclass
class TenantInvoice:
    id: str
    tenant_id: str
    plan_id: str
    period: str                     # e.g. "2026-06"
    amount_minor: int
    currency: str
    seats: int
    status: str = "Issued"          # Issued | Paid
    issued_on: str = ""


# --------------------------------------------------------------------------
# Tenant + tenant-scoped entities
# --------------------------------------------------------------------------
@dataclass
class Bank:
    name: str
    account_title: str
    iban: str


@dataclass
class Branding:
    company_name: str
    lockup: str                     # e.g. "DEALS ABAAD · GFS Builders"
    tagline: str = ""
    primary_color: str = "#0f766e"
    banks: list[Bank] = field(default_factory=list)


@dataclass
class Tenant:
    id: str
    name: str
    country: str                    # "PK" | "AE"
    currency: str                   # "PKR" | "AED"
    default_locale: str             # "en" | "ur" | "ar"
    verticals: tuple[str, ...]
    branding: Branding
    plan_id: str
    seats: int = 5
    status: str = "active"          # active | suspended
    created_on: str = ""


@dataclass
class User:
    tenant_id: str
    username: str
    password_hash: str
    display_name: str
    roles: tuple[str, ...]
    customer_id: Optional[str] = None   # set for portal (customer) users


@dataclass
class Project:
    id: str
    tenant_id: str
    name: str
    location: str = ""
    type: str = ""
    status: str = "Active"


@dataclass
class Unit:
    id: str
    tenant_id: str
    project_id: str
    unit_no: str
    category: str = "Commercial"
    floor: str = ""
    block: str = ""
    size: float = 0.0
    size_unit: str = "sqft"
    rate_minor: int = 0
    standard_price_minor: int = 0
    status: str = "Available"       # Available|Token|Booked|Sold|Possession|Cancelled|Transferred


@dataclass
class Customer:
    id: str
    tenant_id: str
    name: str
    father_name: str = ""
    cnic: str = ""
    mobile: str = ""
    address: str = ""
    nationality: str = ""
    occupation: str = ""


@dataclass
class Booking:
    id: str
    tenant_id: str
    booking_no: str
    customer_id: str
    project_id: str
    unit_id: str
    currency: str
    standard_minor: int
    discount_minor: int
    net_minor: int
    status: str = "Active"
    plan: dict = field(default_factory=dict)
    lines: list[dict] = field(default_factory=list)
    payments: list[dict] = field(default_factory=list)
    created_on: str = ""
    created_by: str = ""


# --------------------------------------------------------------------------
# Abstract contract
# --------------------------------------------------------------------------
class TenantScope:
    """All reads/writes for a single tenant. Bound to one tenant id; there is no
    method here that can address another tenant — that is the isolation guarantee.
    """

    tenant_id: str

    # users / auth
    def get_user(self, username: str) -> Optional[User]: raise NotImplementedError
    def list_users(self) -> list[User]: raise NotImplementedError
    def add_user(self, user: User) -> User: raise NotImplementedError

    # projects
    def create_project(self, project: Project) -> Project: raise NotImplementedError
    def get_project(self, pid: str) -> Optional[Project]: raise NotImplementedError
    def list_projects(self) -> list[Project]: raise NotImplementedError

    # units
    def create_unit(self, unit: Unit) -> Unit: raise NotImplementedError
    def get_unit(self, uid: str) -> Optional[Unit]: raise NotImplementedError
    def list_units(self, project_id: str | None = None) -> list[Unit]: raise NotImplementedError
    def update_unit(self, unit: Unit) -> Unit: raise NotImplementedError

    # customers
    def create_customer(self, customer: Customer) -> Customer: raise NotImplementedError
    def get_customer(self, cid: str) -> Optional[Customer]: raise NotImplementedError
    def list_customers(self) -> list[Customer]: raise NotImplementedError

    # bookings
    def create_booking(self, booking: Booking) -> Booking: raise NotImplementedError
    def get_booking(self, bid: str) -> Optional[Booking]: raise NotImplementedError
    def list_bookings(self) -> list[Booking]: raise NotImplementedError
    def list_bookings_for_customer(self, customer_id: str) -> list[Booking]:
        raise NotImplementedError
    def update_booking(self, booking: Booking) -> Booking: raise NotImplementedError

    # id helpers
    def next_id(self, kind: str) -> str: raise NotImplementedError


class RepsBackend:
    """Platform-level operations + a factory for per-tenant scopes."""

    # tenants
    def add_tenant(self, tenant: Tenant) -> Tenant: raise NotImplementedError
    def get_tenant(self, tenant_id: str) -> Optional[Tenant]: raise NotImplementedError
    def list_tenants(self) -> list[Tenant]: raise NotImplementedError
    def set_tenant_status(self, tenant_id: str, status: str) -> Tenant:
        raise NotImplementedError

    # the only door into tenant data
    def scope(self, tenant_id: str) -> TenantScope: raise NotImplementedError

    # platform admin users (operate the SaaS, not a tenant)
    def get_platform_user(self, username: str) -> Optional[User]: raise NotImplementedError

    # billing catalog + invoices
    def list_plans(self) -> list[Plan]: raise NotImplementedError
    def get_plan(self, plan_id: str) -> Optional[Plan]: raise NotImplementedError
    def add_invoice(self, invoice: TenantInvoice) -> TenantInvoice: raise NotImplementedError
    def list_invoices(self) -> list[TenantInvoice]: raise NotImplementedError
