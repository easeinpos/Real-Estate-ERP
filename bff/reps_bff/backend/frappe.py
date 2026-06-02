"""Production backend adapter: routes each tenant to its own Frappe site.

This is the real headless-ERPNext path (ADR-0001/0002). It is intentionally a
thin adapter: it maps :class:`TenantScope` calls onto Frappe REST
(``/api/resource``) and the whitelisted methods in ``reps.api`` (``/api/method``)
on the **tenant's site**, posting to the ERPNext GL for payments. It needs a
running bench to execute, so the in-memory backend is used for local/CI runs.

Only the wiring shape is provided here; filling in each call is the
"complete DocTypes end-to-end" roadmap item.
"""

from __future__ import annotations

from typing import Optional
from urllib import request as _urlreq

from .base import RepsBackend, Tenant, TenantScope


class FrappeSiteClient:
    """HTTP client for one tenant's Frappe site (token-authenticated)."""

    def __init__(self, base_url: str, api_key: str, api_secret: str) -> None:
        self.base_url = base_url.rstrip("/")
        self._auth = f"token {api_key}:{api_secret}"

    def call_method(self, method: str, payload: dict) -> dict:  # pragma: no cover
        # POST {base_url}/api/method/{method} with Authorization: token ...
        req = _urlreq.Request(
            f"{self.base_url}/api/method/{method}",
            method="POST",
            headers={"Authorization": self._auth, "Content-Type": "application/json"},
        )
        raise NotImplementedError(
            "FrappeBackend requires a running bench; use InMemoryBackend for local/CI"
        )


class FrappeBackend(RepsBackend):  # pragma: no cover - requires a live bench
    """Resolves tenant -> site and delegates to whitelisted ``reps.api`` methods.

    Per ADR-0002 there is one site per tenant, so ``scope(tenant_id)`` returns a
    scope bound to that site's client; it can never address another site.
    """

    def __init__(self, site_resolver) -> None:
        # site_resolver(tenant_id) -> FrappeSiteClient
        self._resolve = site_resolver

    def scope(self, tenant_id: str) -> TenantScope:
        raise NotImplementedError(
            "Wire MemoryTenantScope-equivalent calls onto reps.api whitelisted "
            "methods on the tenant's Frappe site. Tracked in docs/roadmap.md."
        )

    def get_tenant(self, tenant_id: str) -> Optional[Tenant]:
        raise NotImplementedError
