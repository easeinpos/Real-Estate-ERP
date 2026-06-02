"""Platform-operator services: tenant lifecycle, usage, and SaaS billing (§2.2).

These run under a super-admin (platform) session and never touch a tenant's
business data through a tenant scope except to count usage. Provisioning a
tenant creates its isolated store, an admin user, and seeds nothing else — the
tenant admin takes over from there.
"""

from __future__ import annotations

import time
from typing import Optional

from ..auth import hash_password
from ..backend.base import Branding, Tenant, TenantInvoice, User
from ..backend.memory import InMemoryBackend
from ..context import RequestContext
from ..errors import BadRequest, Conflict, NotFound
from ..rbac import TENANT_ADMIN

_VALID_VERTICALS = {"builders", "agencies", "property"}


def _fmt(minor: int, currency: str) -> str:
    whole, frac = divmod(abs(minor), 100)
    grouped = f"{whole:,}"
    return f"{'-' if minor < 0 else ''}{grouped}.{frac:02d} {currency}"


def tenant_dict(t: Tenant) -> dict:
    return {
        "id": t.id,
        "name": t.name,
        "country": t.country,
        "currency": t.currency,
        "default_locale": t.default_locale,
        "verticals": list(t.verticals),
        "plan_id": t.plan_id,
        "seats": t.seats,
        "status": t.status,
        "created_on": t.created_on,
        "company_name": t.branding.company_name,
        "lockup": t.branding.lockup,
    }


def list_tenants(ctx: RequestContext) -> list[dict]:
    return [tenant_dict(t) for t in ctx.backend.list_tenants()]


def provision_tenant(ctx: RequestContext, payload: dict) -> dict:
    backend = ctx.backend
    tenant_id = (payload.get("id") or "").strip().lower()
    if not tenant_id:
        raise BadRequest("Tenant id is required")
    if backend.get_tenant(tenant_id):
        raise Conflict(f"Tenant '{tenant_id}' already exists")

    verticals = tuple(v for v in payload.get("verticals", []) if v in _VALID_VERTICALS)
    if not verticals:
        raise BadRequest("At least one valid vertical is required")
    plan_id = payload.get("plan_id", "")
    if not backend.get_plan(plan_id):
        raise BadRequest(f"Unknown plan: {plan_id}")

    country = payload.get("country", "PK")
    tenant = Tenant(
        id=tenant_id,
        name=payload.get("name", tenant_id),
        country=country,
        currency=payload.get("currency", "PKR" if country == "PK" else "AED"),
        default_locale=payload.get("default_locale", "en"),
        verticals=verticals,
        branding=Branding(
            company_name=payload.get("company_name", payload.get("name", tenant_id)),
            lockup=payload.get("lockup", payload.get("name", tenant_id)),
            tagline=payload.get("tagline", ""),
            primary_color=payload.get("primary_color", "#0f766e"),
            banks=[],
        ),
        plan_id=plan_id,
        seats=int(payload.get("seats", 5)),
        status="active",
        created_on=time.strftime("%Y-%m-%d"),
    )
    backend.add_tenant(tenant)

    # Create the tenant's first admin user inside its isolated store.
    admin_user = payload.get("admin_username", "admin")
    admin_pass = payload.get("admin_password", "demo1234")
    scope = backend.scope(tenant_id)
    scope.add_user(
        User(
            tenant_id=tenant_id,
            username=admin_user,
            password_hash=hash_password(admin_pass),
            display_name=payload.get("admin_name", "Tenant Admin"),
            roles=(TENANT_ADMIN,),
        )
    )
    ctx.audit("tenant.provision", target=tenant_id, name=tenant.name)
    return tenant_dict(tenant)


def set_status(ctx: RequestContext, tenant_id: str, status: str) -> dict:
    if status not in ("active", "suspended"):
        raise BadRequest("status must be 'active' or 'suspended'")
    if ctx.backend.get_tenant(tenant_id) is None:
        raise NotFound("Tenant not found")
    t = ctx.backend.set_tenant_status(tenant_id, status)
    ctx.audit("tenant.status", target=tenant_id, status=status)
    return tenant_dict(t)


def list_plans(ctx: RequestContext) -> list[dict]:
    return [
        {
            "id": p.id,
            "name": p.name,
            "verticals": list(p.verticals),
            "price": _fmt(p.price_minor, p.currency),
            "price_minor": p.price_minor,
            "currency": p.currency,
            "seats": p.seats,
            "period": p.period,
        }
        for p in ctx.backend.list_plans()
    ]


def usage(ctx: RequestContext) -> list[dict]:
    backend = ctx.backend
    out = []
    for t in backend.list_tenants():
        scope = backend.scope(t.id)
        out.append(
            {
                "tenant_id": t.id,
                "name": t.name,
                "status": t.status,
                "users": len(scope.list_users()),
                "projects": len(scope.list_projects()),
                "units": len(scope.list_units()),
                "bookings": len(scope.list_bookings()),
                "seats": t.seats,
            }
        )
    return out


def list_invoices(ctx: RequestContext) -> list[dict]:
    return [
        {
            "id": inv.id,
            "tenant_id": inv.tenant_id,
            "plan_id": inv.plan_id,
            "period": inv.period,
            "amount": _fmt(inv.amount_minor, inv.currency),
            "currency": inv.currency,
            "seats": inv.seats,
            "status": inv.status,
            "issued_on": inv.issued_on,
        }
        for inv in ctx.backend.list_invoices()
    ]


def generate_invoices(ctx: RequestContext, period: Optional[str] = None) -> list[dict]:
    backend = ctx.backend
    period = period or time.strftime("%Y-%m")
    existing = {(inv.tenant_id, inv.period) for inv in backend.list_invoices()}
    created = []
    for t in backend.list_tenants():
        if t.status != "active" or (t.id, period) in existing:
            continue
        plan = backend.get_plan(t.plan_id)
        if plan is None:
            continue
        inv = TenantInvoice(
            id=f"INV-{t.id}-{period}",
            tenant_id=t.id,
            plan_id=plan.id,
            period=period,
            amount_minor=plan.price_minor,
            currency=plan.currency,
            seats=t.seats,
            status="Issued",
            issued_on=time.strftime("%Y-%m-%d"),
        )
        backend.add_invoice(inv)
        created.append(inv.id)
    ctx.audit("billing.generate", target=period, count=len(created))
    return list_invoices(ctx)
