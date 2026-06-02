"""Per-principal token-bucket rate limiting.

Keyed by (tenant, user) so one tenant cannot exhaust another's budget. Uses a
monotonic clock; no external store (a production multi-node deployment would
back this with Redis behind the same interface).
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass


@dataclass
class _Bucket:
    tokens: float
    last: float


class RateLimiter:
    def __init__(self, rate_per_sec: float = 20.0, capacity: int = 40) -> None:
        self._rate = rate_per_sec
        self._capacity = capacity
        self._buckets: dict[str, _Bucket] = {}
        self._lock = threading.RLock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                self._buckets[key] = _Bucket(tokens=self._capacity - 1, last=now)
                return True
            # Refill based on elapsed time, cap at capacity.
            elapsed = now - bucket.last
            bucket.tokens = min(self._capacity, bucket.tokens + elapsed * self._rate)
            bucket.last = now
            if bucket.tokens >= 1:
                bucket.tokens -= 1
                return True
            return False
