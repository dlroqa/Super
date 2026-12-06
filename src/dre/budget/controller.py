"""Central atomic budget controller (INV-006, INV-015, MASTER "Budgets").

Every unit of work is reserved *before* it starts. Reservations are atomic with
respect to the event loop (no awaits inside ``reserve``), so parallel tasks can
never jointly exceed a limit. Retries are charged like first attempts; cache hits
are counted separately and are not charged against provider/fetch limits.

CPU time (ADR-0017) is charged after the fact, from measurements of the work actually done.
Once it is spent, like a passed deadline, no new reservation succeeds. It is a cooperative
limit: work already running is not interrupted.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from dre.config.settings import ProfileBudget


class BudgetExceeded(Exception):
    """Raised when a reservation would exceed a hard limit."""

    def __init__(self, resource: str) -> None:
        super().__init__(f"budget exhausted: {resource}")
        self.resource = resource


@dataclass
class BudgetLimits:
    queries: int
    candidates: int
    page_fetches: int
    provider_requests: int
    bytes: int
    browser_calls: int
    evidence_tokens: int
    rounds: int
    deadline_s: float
    target_sources_min: int
    target_sources_max: int
    cpu_ms: int = 10_000

    @classmethod
    def from_profile(
        cls, p: ProfileBudget, *, evidence_tokens: int | None = None, deadline_cap_s: float | None = None
    ) -> BudgetLimits:
        deadline = p.deadline_s if deadline_cap_s is None else min(p.deadline_s, deadline_cap_s)
        return cls(
            queries=p.queries,
            candidates=p.candidates,
            page_fetches=p.page_fetches,
            provider_requests=p.provider_requests,
            bytes=p.bytes,
            browser_calls=p.browser_calls,
            evidence_tokens=evidence_tokens if evidence_tokens is not None else p.evidence_tokens,
            rounds=p.rounds,
            deadline_s=deadline,
            target_sources_min=p.target_sources_min,
            target_sources_max=p.target_sources_max,
            cpu_ms=p.cpu_ms,
        )


_COUNTED = ("queries", "candidates", "page_fetches", "provider_requests", "bytes", "browser_calls", "rounds")


@dataclass
class BudgetController:
    limits: BudgetLimits
    started: float = field(default_factory=time.monotonic)
    used: dict[str, int] = field(default_factory=lambda: dict.fromkeys(_COUNTED, 0))
    cache_hits: int = 0
    exhausted: set[str] = field(default_factory=set)
    cpu_used_ms: float = 0.0

    def remaining(self, resource: str) -> int:
        limit = int(getattr(self.limits, resource))
        return max(0, limit - self.used[resource])

    def try_reserve(self, resource: str, amount: int = 1) -> bool:
        """Atomically reserve ``amount`` units. Returns False (and records exhaustion) if not possible."""
        if amount < 0:
            raise ValueError("amount must be non-negative")
        if self._stopped():
            return False
        if self.used[resource] + amount > int(getattr(self.limits, resource)):
            self.exhausted.add(resource)
            return False
        self.used[resource] += amount
        return True

    def reserve(self, resource: str, amount: int = 1) -> None:
        if not self.try_reserve(resource, amount):
            raise BudgetExceeded(resource)

    def reserve_up_to(self, resource: str, amount: int) -> int:
        """Reserve as many as possible up to ``amount``; returns the granted number."""
        if self._stopped():
            return 0
        granted = min(amount, self.remaining(resource))
        if granted < amount:
            self.exhausted.add(resource)
        self.used[resource] += granted
        return granted

    def charge_replayed(self, resource: str, amount: int) -> int:
        """Consume up to ``amount`` units for work replayed from cache (no deadline check,
        no exhaustion flag). Returns the units consumed."""
        granted = max(0, min(amount, self.remaining(resource)))
        self.used[resource] += granted
        return granted

    def charge_bytes(self, n: int) -> bool:
        """Charge downloaded bytes after the fact; False when the byte budget is now exceeded."""
        self.used["bytes"] += n
        if self.used["bytes"] > self.limits.bytes:
            self.exhausted.add("bytes")
            return False
        return True

    def charge_cpu(self, ms: float) -> bool:
        """Charge measured CPU time; False when the request's CPU budget is now spent."""
        self.cpu_used_ms += max(0.0, ms)
        if self.cpu_exhausted():
            self.exhausted.add("cpu_ms")
            return False
        return True

    def cpu_exhausted(self) -> bool:
        return self.cpu_used_ms >= self.limits.cpu_ms

    def _stopped(self) -> bool:
        """Global stop conditions: a passed deadline or a spent CPU budget."""
        if self.deadline_passed():
            self.exhausted.add("deadline")
            return True
        if self.cpu_exhausted():
            self.exhausted.add("cpu_ms")
            return True
        return False

    def record_cache_hit(self) -> None:
        self.cache_hits += 1

    def elapsed_s(self) -> float:
        return time.monotonic() - self.started

    def time_left_s(self) -> float:
        return max(0.0, self.limits.deadline_s - self.elapsed_s())

    def deadline_passed(self) -> bool:
        return self.elapsed_s() >= self.limits.deadline_s
