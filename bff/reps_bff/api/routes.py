"""Route table. Each route declares its auth/permission/audit policy, which the
dispatcher enforces uniformly (see :mod:`reps_bff.app`)."""

from __future__ import annotations

from ..router import Router
from . import handlers as h


def register(router: Router) -> None:
    # --- public ---
    router.add("GET", "/api/health", h.health, public=True)
    router.add("GET", "/api/public/tenants", h.public_tenants, public=True)
    router.add("POST", "/api/auth/login", h.login, public=True)

    # --- session ---
    router.add("POST", "/api/auth/logout", h.logout)
    router.add("GET", "/api/me", h.me)
    router.add("GET", "/api/config", h.config)

    # --- catalog ---
    router.add("GET", "/api/projects", h.list_projects, permission="project:read")
    router.add("POST", "/api/projects", h.create_project,
               permission="project:write", audit_action="project.create")
    router.add("GET", "/api/units", h.list_units, permission="unit:read")
    router.add("POST", "/api/units", h.create_unit,
               permission="unit:write", audit_action="unit.create")
    router.add("GET", "/api/customers", h.list_customers, permission="customer:read")
    router.add("POST", "/api/customers", h.create_customer,
               permission="customer:write", audit_action="customer.create")

    # --- bookings + collection ---
    router.add("POST", "/api/payment-plans/preview", h.preview_plan, permission="booking:create")
    router.add("POST", "/api/bookings", h.create_booking, permission="booking:create")
    router.add("GET", "/api/bookings", h.list_bookings, permission="booking:read")
    router.add("GET", "/api/bookings/{id}", h.get_booking, permission="booking:read")
    router.add("POST", "/api/bookings/{id}/payments", h.record_payment, permission="payment:record")
    router.add("GET", "/api/bookings/{id}/statement", h.booking_statement, permission="booking:read")
    router.add("GET", "/api/bookings/{id}/notices", h.booking_notices, permission="booking:read")
    router.add("GET", "/api/bookings/{id}/documents/{doctype}", h.booking_document,
               permission="document:read")
    router.add("GET", "/api/collection/overdue", h.collection_overdue, permission="collection:read")
    router.add("GET", "/api/reports/sales", h.reports_sales, permission="report:read")
    router.add("GET", "/api/audit", h.audit_log, permission="audit:read")

    # --- customer portal ---
    router.add("GET", "/api/portal/bookings", h.portal_bookings, permission="portal:self")
    router.add("GET", "/api/portal/bookings/{id}", h.portal_booking, permission="portal:self")

    # --- platform / super-admin ---
    router.add("GET", "/api/admin/tenants", h.admin_tenants, platform=True)
    router.add("POST", "/api/admin/tenants", h.admin_provision,
               platform=True, audit_action="tenant.provision")
    router.add("POST", "/api/admin/tenants/{id}/status", h.admin_tenant_status, platform=True)
    router.add("GET", "/api/admin/plans", h.admin_plans, platform=True)
    router.add("GET", "/api/admin/usage", h.admin_usage, platform=True)
    router.add("GET", "/api/admin/billing/invoices", h.admin_invoices, platform=True)
    router.add("POST", "/api/admin/billing/invoices/generate", h.admin_generate_invoices,
               platform=True)
