"""Bounded scheduling primitives (MASTER "Provider and scheduling", INV-015).

* Global concurrency limits for searches and page fetches, plus a per-domain cap.
* Retries with exponential backoff and jitter; every attempt is charged to the budget.
* Per-provider circuit breaker and token-bucket rate limiter.
* All waits respect the caller's cancellation scope / deadline (anyio).
"""

from __future__ import annotations

import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TypeVar
from urllib.parse import urlsplit

import anyio

T = TypeVar("T")


def domain_of(url: str) -> str:
    host = (urlsplit(url).hostname or "").casefold()
    return host[4:] if host.startswith("www.") else host


class DomainLimiter:
    """Caps concurrent work per domain (fair FIFO via anyio semaphores)."""

    def __init__(self, per_domain: int, *, max_idle: int = 1024) -> None:
        self._per_domain = per_domain
        self._max_idle = max_idle
        self._sems: dict[str, anyio.Semaphore] = {}

    def for_url(self, url: str) -> anyio.Semaphore:
        d = domain_of(url)
        sem = self._sems.get(d)
        if sem is None:
            if len(self._sems) >= self._max_idle:
                self._evict_idle()
            sem = anyio.Semaphore(self._per_domain)
            self._sems[d] = sem
        return sem

    def _evict_idle(self) -> None:
        """Drop semaphores nobody holds or waits on (REG-017: one per domain ever fetched was
        kept for the engine's lifetime, so a long-running server grew without bound)."""
        for d in [
            d
            for d, s in self._sems.items()
            if s.value == self._per_domain and not s.statistics().tasks_waiting
        ]:
            del self._sems[d]


@dataclass
class CircuitBreaker:
    failure_threshold: int = 5
    reset_after_s: float = 30.0
    failures: int = 0
    opened_at: float | None = None

    def allow(self) -> bool:
        if self.opened_at is None:
            return True
        if time.monotonic() - self.opened_at >= self.reset_after_s:
            # half-open: allow one trial
            self.opened_at = None
            self.failures = self.failure_threshold - 1
            return True
        return False

    def record_success(self) -> None:
        self.failures = 0
        self.opened_at = None

    def record_failure(self) -> None:
        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.opened_at = time.monotonic()


@dataclass
class RateLimiter:
    """Simple token bucket shared by all requests to one provider."""

    rate_per_s: float
    capacity: float = 0.0
    _tokens: float = field(default=0.0, init=False)
    _last: float = field(default_factory=time.monotonic, init=False)
    _lock: anyio.Lock = field(default_factory=anyio.Lock, init=False)

    def __post_init__(self) -> None:
        if self.capacity <= 0:
            self.capacity = max(1.0, self.rate_per_s)
        self._tokens = self.capacity

    async def acquire(self) -> None:
        async with self._lock:
            while True:
                now = time.monotonic()
                self._tokens = min(self.capacity, self._tokens + (now - self._last) * self.rate_per_s)
                self._last = now
                if self._tokens >= 1:
                    self._tokens -= 1
                    return
                await anyio.sleep((1 - self._tokens) / self.rate_per_s)


class RetryableError(Exception):
    """Transient failure worth retrying (network error, 5xx, 429, timeout)."""


async def with_retries(
    op: Callable[[], Awaitable[T]],
    *,
    retries: int,
    charge: Callable[[], bool],
    base_s: float,
    max_s: float,
    rng: random.Random,
) -> T:
    """Run ``op`` with bounded retries. ``charge`` reserves budget for each attempt
    (including the first); if it returns False the last error is re-raised."""
    attempt = 0
    while True:
        if not charge():
            raise BudgetDenied()
        try:
            return await op()
        except RetryableError:
            if attempt >= retries:
                raise
            delay = min(max_s, base_s * (2**attempt)) * (0.5 + rng.random() / 2)
            attempt += 1
            await anyio.sleep(delay)


class BudgetDenied(Exception):
    """The budget controller refused to fund another attempt."""
