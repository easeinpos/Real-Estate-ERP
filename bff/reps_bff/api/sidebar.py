"""Builds the sidebar for a session from the tenant's verticals + user roles.

A module appears only when (a) its vertical is enabled for the tenant (or it is a
common module) and (b) the user holds the required permission — so the same
codebase renders different sidebars per subscription and per role (brief §5).
"""

from __future__ import annotations

from .. import rbac


def _m(mid: str, label: str, perm: str, verticals: tuple[str, ...] = ()) -> dict:
    return {"id": mid, "label": label, "permission": perm, "verticals": verticals}


_CATALOG = [
    ("Customer Relationships", [
        _m("dashboard", "Dashboard", "config:read"),
        _m("leads", "Leads", "lead:read"),
        _m("crm", "Customers", "customer:read"),
        _m("tasks", "Tasks", "config:read"),
    ]),
    ("Sales & Inventory", [
        _m("projects", "Projects", "project:read", ("builders", "property")),
        _m("units", "Units", "unit:read", ("builders", "property")),
        _m("tokens", "Tokens", "token:read", ("builders", "property")),
        _m("bookings", "Bookings", "booking:read", ("builders", "property")),
        _m("maps", "Maps", "project:read", ("builders", "property")),
    ]),
    ("Accounts & Finance", [
        _m("finance", "Finance", "finance:read"),
        _m("approvals", "Approvals", "approval:write"),
        _m("reports", "Reports", "report:read"),
    ]),
    ("Collection & Recovery", [
        _m("collection", "Collection", "collection:read"),
        _m("notices", "Notices", "notice:send"),
    ]),
    ("Property Management", [
        _m("leases", "Rental Agreements", "booking:read", ("property",)),
        _m("tenants", "Tenants", "customer:read", ("property",)),
    ]),
    ("Human Resource", [
        _m("hr", "HR", "hr:read", ("agencies",)),
    ]),
    ("Customer Portal", [
        _m("portal", "Portal", "portal:self"),
    ]),
]

_PLATFORM = [
    ("Platform", [
        {"id": "admin_tenants", "label": "Tenants"},
        {"id": "admin_plans", "label": "Plans"},
        {"id": "admin_billing", "label": "Billing"},
        {"id": "admin_usage", "label": "Usage"},
    ]),
]


def for_tenant(verticals: tuple[str, ...], roles: tuple[str, ...]) -> list[dict]:
    enabled = set(verticals)
    groups = []
    for title, modules in _CATALOG:
        visible = [
            {"id": m["id"], "label": m["label"]}
            for m in modules
            if (not m["verticals"] or enabled & set(m["verticals"]))
            and rbac.has_permission(roles, m["permission"])
        ]
        if visible:
            groups.append({"title": title, "modules": visible})
    return groups


def for_platform() -> list[dict]:
    return [{"title": t, "modules": m} for t, m in _PLATFORM]
