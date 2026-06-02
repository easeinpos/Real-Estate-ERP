"""The BFF application: request dispatch + the stdlib HTTP server.

The :class:`Dispatcher` applies the same security pipeline to every API route —
authenticate, rate-limit, resolve tenant, authorize (RBAC), invoke, audit — so
no handler re-implements it. It is exposed separately from the socket server so
integration tests can drive it directly with :class:`Request` objects (fast, no
network), which is how the tenant-isolation suite runs.
"""

from __future__ import annotations

import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import _bootstrap
from .audit import AuditLog
from .auth import PLATFORM_TENANT, SessionStore
from .backend.memory import InMemoryBackend
from .context import RequestContext
from .errors import ApiError, NotFound, RateLimited, Unauthorized
from .http import Request, Response
from .ratelimit import RateLimiter
from .router import Router

_CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Authorization, Content-Type",
    "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
}
_SECURITY = {"X-Content-Type-Options": "nosniff"}


class Dispatcher:
    def __init__(self, backend, *, sessions=None, audit=None, limiter=None) -> None:
        self.backend = backend
        self.sessions = sessions or SessionStore()
        self.audit = audit or AuditLog()
        self.limiter = limiter or RateLimiter()
        self.router = Router()
        from .api.routes import register

        register(self.router)

    # ----- API dispatch ------------------------------------------------
    def dispatch(self, request: Request) -> Response:
        try:
            return self._dispatch(request)
        except ApiError as err:
            return Response(status=err.status, body=err.to_dict())
        except Exception as exc:  # pragma: no cover - safety net
            return Response(
                status=500,
                body={"error": {"code": "internal_error", "message": str(exc)}},
            )

    def _dispatch(self, request: Request) -> Response:
        route, params, path_exists = self.router.match(request.method, request.path)
        if route is None:
            raise NotFound("Method not allowed" if path_exists else "Not found",
                           status=405 if path_exists else 404,
                           code="method_not_allowed" if path_exists else "not_found")
        request.path_params = params

        if route.public:
            ctx = RequestContext(
                request=request, backend=self.backend, audit_log=self.audit,
                sessions=self.sessions,
            )
            return route.handler(ctx, request)

        # --- authenticate ---
        token = request.bearer_token()
        session = self.sessions.get(token) if token else None
        if session is None:
            raise Unauthorized("Authentication required")

        # --- rate limit (per tenant+user) ---
        if not self.limiter.allow(f"{session.tenant_id}:{session.username}"):
            raise RateLimited("Too many requests")

        # --- resolve tenant scope ---
        tenant = None
        store = None
        if session.tenant_id != PLATFORM_TENANT:
            tenant = self.backend.get_tenant(session.tenant_id)
            if tenant is None:
                raise Unauthorized("Tenant no longer exists")
            if tenant.status == "suspended":
                raise ApiError("Tenant is suspended", status=403, code="tenant_suspended")
            store = self.backend.scope(session.tenant_id)

        if route.platform and session.tenant_id != PLATFORM_TENANT:
            raise ApiError("Platform endpoint", status=403, code="forbidden")

        ctx = RequestContext(
            request=request, backend=self.backend, audit_log=self.audit,
            sessions=self.sessions, session=session, tenant=tenant, store=store,
        )

        # --- authorize ---
        if route.permission:
            ctx.require(route.permission)

        # --- invoke ---
        response = route.handler(ctx, request)

        # --- audit successful mutations ---
        if route.audit_action and response.status < 400:
            ctx.audit(route.audit_action, target=request.path)
        return response

    # ----- static frontend --------------------------------------------
    def serve_static(self, path: str) -> Response:
        root = _bootstrap.FRONTEND_DIR
        rel = path.lstrip("/") or "index.html"
        target = (root / rel).resolve()
        # Prevent path traversal outside the frontend dir.
        if not str(target).startswith(str(root.resolve())) or not target.is_file():
            index = root / "index.html"
            if index.is_file():
                return Response.html(index.read_text(encoding="utf-8"))
            raise NotFound("Not found")
        ctype = _content_type(target.name)
        data = target.read_bytes()
        return Response(status=200, body=data, content_type=ctype)


def _content_type(name: str) -> str:
    if name.endswith(".html"):
        return "text/html; charset=utf-8"
    if name.endswith(".js"):
        return "text/javascript; charset=utf-8"
    if name.endswith(".css"):
        return "text/css; charset=utf-8"
    if name.endswith(".svg"):
        return "image/svg+xml"
    if name.endswith(".json"):
        return "application/json; charset=utf-8"
    return "application/octet-stream"


def build_dispatcher(backend=None, *, seed: bool = True) -> Dispatcher:
    backend = backend or InMemoryBackend()
    if seed and isinstance(backend, InMemoryBackend):
        from .seed import seed_demo

        seed_demo(backend)
    return Dispatcher(backend)


# --------------------------------------------------------------------------
# Socket server
# --------------------------------------------------------------------------
class _Handler(BaseHTTPRequestHandler):
    server_version = "REPS-BFF/0.1"

    def log_message(self, *args) -> None:  # keep the console clean
        return

    def _process(self) -> None:
        parsed = urlsplit(self.path)
        path = parsed.path
        dispatcher: Dispatcher = self.server.dispatcher  # type: ignore[attr-defined]

        if self.command == "OPTIONS":
            self._write(Response(status=204))
            return

        if not path.startswith("/api/"):
            if self.command == "GET":
                try:
                    self._write(dispatcher.serve_static(path))
                except ApiError as err:
                    self._write(Response(status=err.status, body=err.to_dict()))
                return
            self._write(Response(status=404, body={"error": {"code": "not_found"}}))
            return

        query = {k: v[-1] for k, v in parse_qs(parsed.query).items()}
        headers = {k.lower(): v for k, v in self.headers.items()}
        length = int(headers.get("content-length", 0) or 0)
        body = self.rfile.read(length) if length else b""
        request = Request(
            method=self.command, path=path, query=query, headers=headers, raw_body=body
        )
        self._write(dispatcher.dispatch(request))

    do_GET = do_POST = do_PUT = do_DELETE = do_OPTIONS = _process

    def _write(self, response: Response) -> None:
        payload = response.encode()
        self.send_response(response.status)
        self.send_header("Content-Type", response.content_type)
        self.send_header("Content-Length", str(len(payload)))
        for key, value in {**_CORS, **_SECURITY, **response.headers}.items():
            self.send_header(key, value)
        self.end_headers()
        if payload:
            self.wfile.write(payload)


def make_server(host: str = "127.0.0.1", port: int = 8080, backend=None) -> ThreadingHTTPServer:
    dispatcher = build_dispatcher(backend)
    server = ThreadingHTTPServer((host, port), _Handler)
    server.dispatcher = dispatcher  # type: ignore[attr-defined]
    return server


def run() -> None:
    host = os.environ.get("REPS_HOST", "127.0.0.1")
    port = int(os.environ.get("REPS_PORT", "8080"))
    server = make_server(host, port)
    print(f"REPS BFF + frontend on http://{host}:{port}  (Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nshutting down")
        server.shutdown()
