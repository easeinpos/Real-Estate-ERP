"""The per-request context passed to every handler.

It bundles the authenticated principal, the tenant-scoped store (or ``None`` for
platform/super-admin sessions), the platform backend, and helpers for RBAC and
audit — so handlers express intent (``ctx.require("booking:create")``,
``ctx.audit(...)``) without touching the plumbing.
"""

from __future__ import annotations

from typing import Any, Optional

from . import rbac
from .audit import AuditLog
from .auth import Session
from .backend.base import RepsBackend, Tenant, TenantScope
from .errors import BadRequest, Forbidden
from .http import Request


class RequestContext:
    def __init__(
        self,
        *,
        request: Request,
        backend: RepsBackend,
        audit_log: AuditLog,
        sessions=None,
        session: Optional[Session] = None,
        tenant: Optional[Tenant] = None,
        store: Optional[TenantScope] = None,
    ) -> None:
        self.request = request
        self.backend = backend
        self.audit_log = audit_log
        self.sessions = sessions   # SessionStore, for login/logout handlers
        self.session = session
        self.tenant = tenant
        self.store = store

    @property
    def roles(self) -> tuple[str, ...]:
        return self.session.roles if self.session else ()

    @property
    def actor(self) -> str:
        return self.session.username if self.session else "anonymous"

    @property
    def tenant_id(self) -> str:
        return self.tenant.id if self.tenant else (self.session.tenant_id if self.session else "")

    def require(self, permission: str) -> None:
        rbac.require(self.roles, permission)

    def require_tenant(self) -> TenantScope:
        if self.store is None:
            raise BadRequest("This endpoint operates on a tenant; use a tenant login")
        return self.store

    def require_own_customer(self, customer_id: str) -> None:
        """Record-level guard for the customer portal."""
        if self.session and self.session.customer_id:
            if customer_id != self.session.customer_id:
                raise Forbidden("Customers may only access their own records")

    def audit(self, action: str, target: str = "", **meta: Any) -> None:
        self.audit_log.record(
            tenant_id=self.tenant_id or "$platform",
            actor=self.actor,
            action=action,
            target=target,
            meta=meta,
        )
