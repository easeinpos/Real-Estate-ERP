"""A tiny regex router: maps (method, path-template) to handlers + metadata.

Path templates use ``{name}`` segments, e.g. ``/api/bookings/{id}``. Route
metadata carries the auth/permission policy the dispatcher enforces uniformly,
so individual handlers never re-implement auth checks.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Optional

# A handler takes (context, request) and returns a Response.
Handler = Callable[..., "object"]

_PARAM = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def _compile(template: str) -> re.Pattern[str]:
    regex = _PARAM.sub(lambda m: f"(?P<{m.group(1)}>[^/]+)", template)
    return re.compile(f"^{regex}$")


@dataclass
class Route:
    method: str
    pattern: re.Pattern[str]
    handler: Handler
    public: bool = False           # no authentication required
    permission: Optional[str] = None  # required RBAC permission, if any
    platform: bool = False         # platform-scoped (super-admin), not a tenant
    audit_action: Optional[str] = None  # auto-audit label for mutations


class Router:
    def __init__(self) -> None:
        self._routes: list[Route] = []

    def add(
        self,
        method: str,
        template: str,
        handler: Handler,
        *,
        public: bool = False,
        permission: str | None = None,
        platform: bool = False,
        audit_action: str | None = None,
    ) -> None:
        self._routes.append(
            Route(
                method=method.upper(),
                pattern=_compile(template),
                handler=handler,
                public=public,
                permission=permission,
                platform=platform,
                audit_action=audit_action,
            )
        )

    def match(self, method: str, path: str) -> tuple[Optional[Route], dict[str, str], bool]:
        """Return (route, path_params, path_exists).

        ``path_exists`` distinguishes 404 (no such path) from 405 (path exists
        but not for this method).
        """
        path_exists = False
        for route in self._routes:
            m = route.pattern.match(path)
            if m:
                path_exists = True
                if route.method == method.upper():
                    return route, m.groupdict(), True
        return None, {}, path_exists
