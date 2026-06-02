"""Request handlers. Each takes (ctx, request) and returns a Response.

Authentication, RBAC and audit are applied by the dispatcher based on route
metadata, so handlers focus on input mapping + delegating to services.
"""

from __future__ import annotations

from reps.core.money import Money

from .. import rbac
from ..auth import PLATFORM_TENANT, verify_password
from ..backend.base import Customer, Project, Unit
from ..documents import render_document
from ..errors import BadRequest, NotFound, Unauthorized
from ..http import Request, Response
from ..services import bookings as booking_svc
from ..services import platform as platform_svc
from . import sidebar


# --------------------------------------------------------------------------
# Auth + config
# --------------------------------------------------------------------------
def health(ctx, req: Request) -> Response:
    return Response.json_({"status": "ok", "service": "reps-bff"})


def public_tenants(ctx, req: Request) -> Response:
    """Lightweight list for the login screen (ids + names only)."""
    tenants = [{"id": t.id, "name": t.name} for t in ctx.backend.list_tenants()]
    return Response.json_({"tenants": tenants})


def login(ctx, req: Request) -> Response:
    data = req.json()
    tenant_id = (data.get("tenant_id") or "").strip()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not tenant_id or not username:
        raise BadRequest("tenant_id and username are required")

    if tenant_id == PLATFORM_TENANT:
        user = ctx.backend.get_platform_user(username)
        customer_id = None
    else:
        tenant = ctx.backend.get_tenant(tenant_id)
        if tenant is None:
            raise Unauthorized("Invalid credentials")
        if tenant.status == "suspended":
            raise Unauthorized("This workspace is suspended; contact the operator")
        user = ctx.backend.scope(tenant_id).get_user(username)
        customer_id = user.customer_id if user else None

    if user is None or not verify_password(password, user.password_hash):
        raise Unauthorized("Invalid credentials")

    session = ctx.sessions.create(
        tenant_id=tenant_id,
        username=user.username,
        roles=tuple(user.roles),
        display_name=user.display_name,
        customer_id=customer_id,
    )
    ctx.audit_log.record(tenant_id=tenant_id, actor=user.username, action="auth.login")
    return Response.json_(
        {
            "token": session.token,
            "user": _user_payload(session),
        }
    )


def logout(ctx, req: Request) -> Response:
    token = req.bearer_token()
    if token:
        ctx.sessions.revoke(token)
    return Response.no_content()


def me(ctx, req: Request) -> Response:
    return Response.json_({"user": _user_payload(ctx.session)})


def config(ctx, req: Request) -> Response:
    is_platform = ctx.session.tenant_id == PLATFORM_TENANT
    if is_platform:
        return Response.json_(
            {
                "is_platform": True,
                "user": _user_payload(ctx.session),
                "sidebar": sidebar.for_platform(),
            }
        )
    t = ctx.tenant
    return Response.json_(
        {
            "is_platform": False,
            "user": _user_payload(ctx.session),
            "tenant": {
                "id": t.id,
                "name": t.name,
                "country": t.country,
                "currency": t.currency,
                "default_locale": t.default_locale,
                "verticals": list(t.verticals),
                "branding": {
                    "company_name": t.branding.company_name,
                    "lockup": t.branding.lockup,
                    "tagline": t.branding.tagline,
                    "primary_color": t.branding.primary_color,
                },
            },
            "sidebar": sidebar.for_tenant(t.verticals, ctx.session.roles),
        }
    )


def _user_payload(session) -> dict:
    return {
        "username": session.username,
        "display_name": session.display_name,
        "roles": list(session.roles),
        "tenant_id": session.tenant_id,
        "is_platform": session.tenant_id == PLATFORM_TENANT,
        "customer_id": session.customer_id,
    }


# --------------------------------------------------------------------------
# Catalog: projects / units / customers
# --------------------------------------------------------------------------
def list_projects(ctx, req: Request) -> Response:
    store = ctx.require_tenant()
    return Response.json_(
        {"projects": [_project_dict(p) for p in store.list_projects()]}
    )


def create_project(ctx, req: Request) -> Response:
    store = ctx.require_tenant()
    data = req.json()
    if not data.get("name"):
        raise BadRequest("name is required")
    project = Project(
        id=store.next_id("PRJ"),
        tenant_id=store.tenant_id,
        name=data["name"],
        location=data.get("location", ""),
        type=data.get("type", ""),
        status=data.get("status", "Active"),
    )
    store.create_project(project)
    return Response.json_(_project_dict(project), status=201)


def list_units(ctx, req: Request) -> Response:
    store = ctx.require_tenant()
    units = store.list_units(req.query.get("project_id"))
    return Response.json_({"units": [_unit_dict(u, ctx.tenant.currency) for u in units]})


def create_unit(ctx, req: Request) -> Response:
    store = ctx.require_tenant()
    data = req.json()
    if not store.get_project(data.get("project_id", "")):
        raise BadRequest("project_id must reference an existing project")
    currency = ctx.tenant.currency
    unit = Unit(
        id=store.next_id("UNIT"),
        tenant_id=store.tenant_id,
        project_id=data["project_id"],
        unit_no=data.get("unit_no", ""),
        category=data.get("category", "Commercial"),
        floor=data.get("floor", ""),
        block=data.get("block", ""),
        size=float(data.get("size", 0) or 0),
        size_unit=data.get("size_unit", "sqft"),
        rate_minor=Money.of(str(data.get("rate", 0) or 0), currency).minor,
        standard_price_minor=Money.of(str(data.get("standard_price", 0) or 0), currency).minor,
        status=data.get("status", "Available"),
    )
    store.create_unit(unit)
    return Response.json_(_unit_dict(unit, currency), status=201)


def list_customers(ctx, req: Request) -> Response:
    store = ctx.require_tenant()
    return Response.json_(
        {"customers": [_customer_dict(c) for c in store.list_customers()]}
    )


def create_customer(ctx, req: Request) -> Response:
    store = ctx.require_tenant()
    data = req.json()
    if not data.get("name"):
        raise BadRequest("name is required")
    customer = Customer(
        id=store.next_id("CUST"),
        tenant_id=store.tenant_id,
        name=data["name"],
        father_name=data.get("father_name", ""),
        cnic=data.get("cnic", ""),
        mobile=data.get("mobile", ""),
        address=data.get("address", ""),
        nationality=data.get("nationality", ""),
        occupation=data.get("occupation", ""),
    )
    store.create_customer(customer)
    return Response.json_(_customer_dict(customer), status=201)


# --------------------------------------------------------------------------
# Bookings + collection
# --------------------------------------------------------------------------
def preview_plan(ctx, req: Request) -> Response:
    return Response.json_(booking_svc.preview(req.json().get("plan", req.json())))


def create_booking(ctx, req: Request) -> Response:
    return Response.json_(booking_svc.create_booking(ctx, req.json()), status=201)


def list_bookings(ctx, req: Request) -> Response:
    store = ctx.require_tenant()
    return Response.json_(
        {"bookings": [booking_svc.summary(ctx, b) for b in store.list_bookings()]}
    )


def get_booking(ctx, req: Request) -> Response:
    store = ctx.require_tenant()
    booking = store.get_booking(req.path_params["id"])
    if booking is None:
        raise NotFound("Booking not found")
    return Response.json_(booking_svc.view(ctx, booking))


def record_payment(ctx, req: Request) -> Response:
    return Response.json_(
        booking_svc.record_payment(ctx, req.path_params["id"], req.json())
    )


def booking_statement(ctx, req: Request) -> Response:
    return Response.json_(
        booking_svc.statement(ctx, req.path_params["id"], req.query.get("as_of"))
    )


def booking_notices(ctx, req: Request) -> Response:
    return Response.json_(booking_svc.notices(ctx, req.path_params["id"]))


def booking_document(ctx, req: Request) -> Response:
    html = render_document(
        ctx, req.path_params["id"], req.path_params["doctype"], req.query.get("lang")
    )
    return Response.html(html)


def collection_overdue(ctx, req: Request) -> Response:
    return Response.json_(booking_svc.overdue_dashboard(ctx))


def reports_sales(ctx, req: Request) -> Response:
    store = ctx.require_tenant()
    bookings = store.list_bookings()
    units = store.list_units()
    summaries = [booking_svc.summary(ctx, b) for b in bookings]
    status_counts: dict[str, int] = {}
    for u in units:
        status_counts[u.status] = status_counts.get(u.status, 0) + 1
    return Response.json_(
        {
            "currency": ctx.tenant.currency,
            "bookings": len(bookings),
            "units_total": len(units),
            "inventory_status": status_counts,
            "recent": summaries[-10:],
        }
    )


def audit_log(ctx, req: Request) -> Response:
    entries = ctx.audit_log.list(ctx.tenant_id)
    return Response.json_({"entries": [e.to_dict() for e in entries]})


# --------------------------------------------------------------------------
# Customer portal (record-scoped to the logged-in customer)
# --------------------------------------------------------------------------
def portal_bookings(ctx, req: Request) -> Response:
    store = ctx.require_tenant()
    cid = ctx.session.customer_id
    if not cid:
        raise BadRequest("This account is not linked to a customer")
    bookings = store.list_bookings_for_customer(cid)
    return Response.json_({"bookings": [booking_svc.summary(ctx, b) for b in bookings]})


def portal_booking(ctx, req: Request) -> Response:
    store = ctx.require_tenant()
    booking = store.get_booking(req.path_params["id"])
    if booking is None:
        raise NotFound("Booking not found")
    ctx.require_own_customer(booking.customer_id)
    return Response.json_(booking_svc.view(ctx, booking))


# --------------------------------------------------------------------------
# Platform / super-admin
# --------------------------------------------------------------------------
def admin_tenants(ctx, req: Request) -> Response:
    return Response.json_({"tenants": platform_svc.list_tenants(ctx)})


def admin_provision(ctx, req: Request) -> Response:
    return Response.json_(platform_svc.provision_tenant(ctx, req.json()), status=201)


def admin_tenant_status(ctx, req: Request) -> Response:
    status = req.json().get("status", "")
    return Response.json_(platform_svc.set_status(ctx, req.path_params["id"], status))


def admin_plans(ctx, req: Request) -> Response:
    return Response.json_({"plans": platform_svc.list_plans(ctx)})


def admin_usage(ctx, req: Request) -> Response:
    return Response.json_({"usage": platform_svc.usage(ctx)})


def admin_invoices(ctx, req: Request) -> Response:
    return Response.json_({"invoices": platform_svc.list_invoices(ctx)})


def admin_generate_invoices(ctx, req: Request) -> Response:
    period = req.json().get("period")
    return Response.json_({"invoices": platform_svc.generate_invoices(ctx, period)})


# --------------------------------------------------------------------------
# small serializers
# --------------------------------------------------------------------------
def _project_dict(p) -> dict:
    return {"id": p.id, "name": p.name, "location": p.location, "type": p.type, "status": p.status}


def _unit_dict(u, currency: str) -> dict:
    return {
        "id": u.id,
        "project_id": u.project_id,
        "unit_no": u.unit_no,
        "category": u.category,
        "floor": u.floor,
        "block": u.block,
        "size": u.size,
        "size_unit": u.size_unit,
        "rate": Money(u.rate_minor, currency).format(),
        "standard_price": Money(u.standard_price_minor, currency).format(),
        "standard_price_minor": u.standard_price_minor,
        "status": u.status,
    }


def _customer_dict(c) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "father_name": c.father_name,
        "cnic": c.cnic,
        "mobile": c.mobile,
        "address": c.address,
        "nationality": c.nationality,
        "occupation": c.occupation,
    }
