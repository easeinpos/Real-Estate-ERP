"""Authentication: password hashing (PBKDF2) and bearer-token sessions.

No third-party crypto — uses ``hashlib.pbkdf2_hmac`` and ``secrets``. Sessions
are server-side and carry the resolved tenant + roles so the dispatcher can
build the request context without re-reading the user each call.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
from dataclasses import dataclass

_DEFAULT_ROUNDS = 120_000
PLATFORM_TENANT = "$platform"   # sentinel tenant id for super-admin sessions


def _rounds() -> int:
    # Overridable so CI/tests can hash cheaply; production keeps the secure default.
    return int(os.environ.get("REPS_PBKDF2_ROUNDS", _DEFAULT_ROUNDS))


def hash_password(password: str) -> str:
    rounds = _rounds()
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, rounds)
    return f"pbkdf2_sha256${rounds}${salt.hex()}${dk.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algo, rounds, salt_hex, hash_hex = encoded.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(rounds)
        )
        return hmac.compare_digest(dk.hex(), hash_hex)
    except (ValueError, TypeError):
        return False


@dataclass
class Session:
    token: str
    tenant_id: str
    username: str
    roles: tuple[str, ...]
    display_name: str
    customer_id: str | None
    expires_at: float


class SessionStore:
    def __init__(self, ttl_seconds: int = 8 * 3600) -> None:
        self._ttl = ttl_seconds
        self._sessions: dict[str, Session] = {}
        self._lock = threading.RLock()

    def create(
        self,
        *,
        tenant_id: str,
        username: str,
        roles: tuple[str, ...],
        display_name: str,
        customer_id: str | None = None,
    ) -> Session:
        token = secrets.token_urlsafe(32)
        session = Session(
            token=token,
            tenant_id=tenant_id,
            username=username,
            roles=roles,
            display_name=display_name,
            customer_id=customer_id,
            expires_at=time.time() + self._ttl,
        )
        with self._lock:
            self._sessions[token] = session
        return session

    def get(self, token: str) -> Session | None:
        with self._lock:
            session = self._sessions.get(token)
            if session is None:
                return None
            if session.expires_at < time.time():
                del self._sessions[token]
                return None
            return session

    def revoke(self, token: str) -> None:
        with self._lock:
            self._sessions.pop(token, None)
