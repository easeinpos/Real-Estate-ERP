"""Role-based access control (brief §9).

Roles map to a set of granular permissions; ``"*"`` is a wildcard (platform
super-admin). The dispatcher calls :func:`require` based on each route's declared
permission, so authorization lives in one place rather than scattered through
handlers. Record-level scoping (a customer only sees their own bookings, a
dealer only their pipeline) is layered on top inside the relevant services.
"""

from __future__ import annotations

from typing import Iterable

from .errors import Forbidden

# Canonical roles
SUPER_ADMIN = "Super Admin"
TENANT_ADMIN = "Tenant Admin"
SALES_OFFICER = "Sales Officer"
ACCOUNTS_OFFICER = "Accounts Officer"
MANAGER = "Manager"               # approver / maker-checker
COLLECTION_OFFICER = "Collection Officer"
DEALER = "Dealer"
HR = "HR"
CUSTOMER = "Customer"

ROLE_PERMISSIONS: dict[str, set[str]] = {
    # Platform operator — manages tenants/plans/billing, NOT tenant business data.
    SUPER_ADMIN: {"*"},
    TENANT_ADMIN: {
        "config:read", "config:write", "user:read", "user:write",
        "project:read", "project:write", "unit:read", "unit:write",
        "customer:read", "customer:write", "lead:read", "lead:write",
        "token:read", "token:write",
        "booking:read", "booking:create", "booking:write", "booking:cancel",
        "payment:record", "payment:approve",
        "finance:read", "voucher:write", "journal:write", "approval:write",
        "collection:read", "notice:send", "report:read", "document:read",
        "audit:read",
    },
    SALES_OFFICER: {
        "config:read", "project:read", "unit:read", "customer:read",
        "customer:write", "lead:read", "lead:write", "token:read", "token:write",
        "booking:read", "booking:create", "booking:write",
        "report:read", "document:read",
    },
    ACCOUNTS_OFFICER: {
        "config:read", "project:read", "unit:read", "customer:read",
        "booking:read", "payment:record", "finance:read", "voucher:write",
        "journal:write", "collection:read", "report:read", "document:read",
    },
    MANAGER: {
        "config:read", "project:read", "unit:read", "customer:read",
        "booking:read", "booking:write", "booking:cancel", "payment:record",
        "payment:approve", "approval:write", "finance:read", "collection:read",
        "notice:send", "report:read", "document:read", "audit:read",
    },
    COLLECTION_OFFICER: {
        "config:read", "project:read", "unit:read", "customer:read",
        "booking:read", "payment:record", "collection:read", "notice:send",
        "report:read", "document:read",
    },
    DEALER: {
        "config:read", "project:read", "unit:read", "token:read",
        "booking:read", "report:read",
    },
    HR: {"config:read", "hr:read", "hr:write", "report:read"},
    CUSTOMER: {"config:read", "portal:self", "document:read"},
}


def permissions_for(roles: Iterable[str]) -> set[str]:
    perms: set[str] = set()
    for role in roles:
        perms |= ROLE_PERMISSIONS.get(role, set())
    return perms


def has_permission(roles: Iterable[str], permission: str) -> bool:
    perms = permissions_for(roles)
    return "*" in perms or permission in perms


def require(roles: Iterable[str], permission: str) -> None:
    if not has_permission(roles, permission):
        raise Forbidden(f"Missing required permission: {permission}")
