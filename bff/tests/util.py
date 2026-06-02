"""Test client that drives the dispatcher directly (no sockets)."""

from __future__ import annotations

import json
from typing import Any

from reps_bff.app import Dispatcher, build_dispatcher
from reps_bff.http import Request, Response


class Client:
    def __init__(self, dispatcher: Dispatcher | None = None) -> None:
        self.d = dispatcher or build_dispatcher()
        self.token: str | None = None

    def request(
        self, method: str, path: str, *, body: Any = None, query: dict | None = None,
        token: str | None = ...,  # type: ignore[assignment]
    ) -> Response:
        headers = {}
        use_token = self.token if token is ... else token
        if use_token:
            headers["authorization"] = f"Bearer {use_token}"
        raw = json.dumps(body).encode() if body is not None else b""
        req = Request(method=method, path=path, query=query or {}, headers=headers, raw_body=raw)
        return self.d.dispatch(req)

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, **kw):
        return self.request("POST", path, **kw)

    def login(self, tenant_id: str, username: str, password: str = "demo1234") -> Response:
        r = self.post("/api/auth/login", body={
            "tenant_id": tenant_id, "username": username, "password": password,
        })
        if r.status == 200:
            self.token = r.body["token"]
        return r


def logged_in(tenant_id: str, username: str, dispatcher: Dispatcher | None = None) -> Client:
    c = Client(dispatcher)
    r = c.login(tenant_id, username)
    assert r.status == 200, f"login failed: {r.status} {r.body}"
    return c
