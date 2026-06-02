"""Append-only audit trail for financial and contractual actions (brief §2.4).

Entries are scoped per tenant and never mutated. The dispatcher records an entry
automatically for any route that declares an ``audit_action``; services can also
log explicitly with richer metadata (e.g. the GL reference for a payment).
"""

from __future__ import annotations

import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class AuditEntry:
    id: int
    ts: float
    tenant_id: str
    actor: str
    action: str
    target: str
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["ts_iso"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.ts))
        return d


class AuditLog:
    def __init__(self) -> None:
        self._entries: list[AuditEntry] = []
        self._seq = 0
        self._lock = threading.RLock()

    def record(
        self,
        *,
        tenant_id: str,
        actor: str,
        action: str,
        target: str = "",
        meta: dict | None = None,
    ) -> AuditEntry:
        with self._lock:
            self._seq += 1
            entry = AuditEntry(
                id=self._seq,
                ts=time.time(),
                tenant_id=tenant_id,
                actor=actor,
                action=action,
                target=target,
                meta=meta or {},
            )
            self._entries.append(entry)
            return entry

    def list(self, tenant_id: str, limit: int = 200) -> list[AuditEntry]:
        items = [e for e in self._entries if e.tenant_id == tenant_id]
        return list(reversed(items[-limit:]))
