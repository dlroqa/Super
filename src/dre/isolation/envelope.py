"""Strict-mode memory envelope: start-up admission and worker memory reservations (REG-039, ADR-0033).

REG-039: with a cgroup v2 ``memory.max`` on the service, a worker allowed more address space
than the cgroup has left drove the cgroup to OOM. The kernel killed the worker first
(``oom_score_adj`` 1000) and then, 0.6-1.6 ms later and before the worker's memory was freed,
the service. Worker OOM priority does not protect the service.

The fix is to never let the workers' *permitted* memory exceed what the cgroup has left for
them. Each strict worker's address space is capped by ``RLIMIT_AS`` (the kernel fails its
allocations), so its resident memory can never exceed ``memory_mb``. If

    service_reserve + other_consumers + ipc_buffers + workers x (memory_mb + kernel_overhead)
    + headroom  <=  effective memory.max

then the workers, at their limits, cannot push the cgroup over its ceiling. This module:

- reads the effective ceiling: the tightest ``memory.max`` on this process's cgroup **and every
  ancestor**, failing closed when a level cannot be read (:func:`read_memory_scope`);
- computes the envelope from the configuration and measured start-up usage
  (:func:`plan_envelope`), so strict start-up refuses a configuration that cannot fit;
- reserves each worker's memory atomically before it is spawned and releases it only after the
  process has been reaped (:class:`MemoryEnvelope`), so replacements cannot overlap the memory of
  a worker that is still exiting;
- before each spawn, re-measures the service side (cgroup usage minus the live workers' resident
  memory) and refuses the spawn when the service has outgrown its reserve.

**What this is not:** a kernel-level isolation guarantee. The service process itself has no
kernel memory limit separate from the workers: if the service outgrows its declared reserve
(for example an unbounded number of queued pages across many concurrent requests), the cgroup can
still reach OOM, and the kernel may then kill the service. The per-spawn check narrows that
window; it does not close it. The stronger alternative, a delegated child cgroup with its own
``memory.max`` for the workers, is evaluated in ADR-0033 and not implemented.
"""

from __future__ import annotations

import os
import sys
import threading
from dataclasses import dataclass, field

MIB = 1024 * 1024


# ---------------------------------------------------------------------------- cgroup reading
@dataclass(frozen=True)
class MemoryScope:
    """This process's cgroup v2 memory scope.

    ``ceiling``: tightest ``memory.max`` over the own cgroup and its ancestors (None: no limit,
    or unknown, see ``reason``). ``limiting_dir``: the cgroup directory that sets it, whose usage
    is the enforcement scope. ``unreadable``: levels whose ``memory.max`` exists but could not be
    read; any entry makes the ceiling unknown (fail closed).
    """

    ceiling: int | None
    limiting_dir: str | None
    levels: tuple[tuple[str, int | None], ...] = ()
    unreadable: tuple[str, ...] = ()
    reason: str | None = None


def read_memory_scope(proc_cgroup: str = "/proc/self/cgroup", root: str = "/sys/fs/cgroup") -> MemoryScope:
    try:
        with open(proc_cgroup, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return MemoryScope(None, None, reason=f"{proc_cgroup} unreadable (not Linux, or no /proc)")
    path = next((ln[3:] for ln in lines if ln.startswith("0::")), None)
    if path is None:
        return MemoryScope(None, None, reason="no cgroup v2 entry (cgroup v1 or hybrid hierarchy)")
    parts = [p for p in path.strip("/").split("/") if p]
    levels: list[tuple[str, int | None]] = []
    unreadable: list[str] = []
    best: int | None = None
    best_dir: str | None = None
    for i in range(len(parts), -1, -1):
        d = os.path.join(root, *parts[:i])
        f = os.path.join(d, "memory.max")
        try:
            with open(f, encoding="utf-8") as fh:
                raw = fh.read().strip()
        except FileNotFoundError:
            continue  # the hierarchy root, or a level outside this namespace: no limit there
        except OSError:
            unreadable.append(f)
            continue
        if raw.isdigit():
            v = int(raw)
            levels.append((d, v))
            if best is None or v < best:
                best, best_dir = v, d
        elif raw == "max":
            levels.append((d, None))
        else:
            unreadable.append(f)
    if unreadable:
        return MemoryScope(
            None,
            None,
            tuple(levels),
            tuple(unreadable),
            reason="memory.max unreadable at " + ", ".join(unreadable),
        )
    return MemoryScope(
        best, best_dir, tuple(levels), reason=None if best is not None else "no memory.max set"
    )


def cgroup_unreclaimable_bytes(cgroup_dir: str) -> int | None:
    """``memory.current`` minus reclaimable page cache (``active_file`` + ``inactive_file``):
    the memory the kernel must find when the cgroup reaches its ceiling. None if unreadable."""
    try:
        with open(os.path.join(cgroup_dir, "memory.current"), encoding="utf-8") as fh:
            current = int(fh.read().strip())
        stat: dict[str, int] = {}
        with open(os.path.join(cgroup_dir, "memory.stat"), encoding="utf-8") as fh:
            for line in fh:
                k, _, v = line.partition(" ")
                if k in ("active_file", "inactive_file"):
                    stat[k] = int(v)
    except (OSError, ValueError):
        return None
    return max(0, current - stat.get("active_file", 0) - stat.get("inactive_file", 0))


def process_rss_bytes(pid: int | str = "self") -> int | None:
    """Resident memory of ``pid`` (Linux /proc), or None."""
    try:
        with open(f"/proc/{pid}/statm", encoding="ascii") as fh:
            return int(fh.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError, IndexError, AttributeError):
        return None


# ---------------------------------------------------------------------------- the plan
@dataclass(frozen=True)
class WorkerClass:
    """One pool's contribution: ``count`` workers, each capped at ``memory_mb`` by RLIMIT_AS."""

    name: str
    count: int
    memory_mb: int


@dataclass(frozen=True)
class EnvelopePlan:
    ceiling: int
    service_reserve: int
    service_floor: int  # measured service RSS + in-flight fetch buffers; must fit in the reserve
    other_consumers: int
    ipc_buffers: int
    worker_reservations: int
    kernel_overhead: int
    headroom: int
    workers: tuple[WorkerClass, ...]
    per_worker: dict[str, int] = field(default_factory=dict)

    @property
    def required(self) -> int:
        return (
            self.service_reserve
            + self.other_consumers
            + self.ipc_buffers
            + self.worker_reservations
            + self.headroom
        )

    @property
    def fits(self) -> bool:
        return self.required <= self.ceiling and self.service_floor <= self.service_reserve

    def problems(self) -> list[str]:
        out = []
        if self.service_floor > self.service_reserve:
            out.append(
                f"the service already needs {self.service_floor // MIB} MiB (measured RSS plus "
                f"in-flight fetch buffers) but service_reserve_mb is {self.service_reserve // MIB}"
            )
        if self.required > self.ceiling:
            out.append(
                f"the envelope needs {self.required // MIB} MiB but the cgroup ceiling is "
                f"{self.ceiling // MIB} MiB"
            )
        return out

    def to_dict(self) -> dict[str, object]:
        return {
            "ceiling_mib": round(self.ceiling / MIB, 1),
            "required_mib": round(self.required / MIB, 1),
            "fits": self.fits,
            "service_reserve_mib": round(self.service_reserve / MIB, 1),
            "service_floor_mib": round(self.service_floor / MIB, 1),
            "other_consumers_mib": round(self.other_consumers / MIB, 1),
            "ipc_buffers_mib": round(self.ipc_buffers / MIB, 1),
            "worker_reservations_mib": round(self.worker_reservations / MIB, 1),
            "kernel_overhead_per_worker_mib": round(self.kernel_overhead / MIB, 1),
            "headroom_mib": round(self.headroom / MIB, 1),
            "workers": [f"{w.name}: {w.count} x {w.memory_mb} MiB" for w in self.workers],
        }


def plan_envelope(
    *,
    ceiling: int,
    workers: tuple[WorkerClass, ...],
    service_reserve_mb: int,
    kernel_overhead_mb: int,
    headroom_mb: int,
    ipc_bytes_per_worker: int,
    fetch_buffer_bytes: int,
    service_rss: int,
    other_consumers: int,
) -> EnvelopePlan:
    """The conservative envelope. Every term is an upper bound except ``service_reserve``, which
    the operator declares and the start-up check only proves is not already exceeded."""
    overhead = kernel_overhead_mb * MIB
    per = {w.name: w.memory_mb * MIB + overhead for w in workers}
    n = sum(w.count for w in workers)
    return EnvelopePlan(
        ceiling=ceiling,
        service_reserve=service_reserve_mb * MIB,
        service_floor=service_rss + fetch_buffer_bytes,
        other_consumers=max(0, other_consumers),
        ipc_buffers=n * ipc_bytes_per_worker,
        worker_reservations=sum(w.count * per[w.name] for w in workers),
        kernel_overhead=overhead,
        headroom=headroom_mb * MIB,
        workers=workers,
        per_worker=per,
    )


def max_worker_memory_mb(
    *,
    ceiling: int,
    count: int,
    service_reserve_mb: int,
    kernel_overhead_mb: int,
    headroom_mb: int,
    ipc_bytes_per_worker: int,
    other_consumers: int = 0,
) -> int:
    """Operator helper: the largest per-worker ``memory_mb`` that fits ``count`` workers."""
    left = (
        ceiling
        - service_reserve_mb * MIB
        - max(0, other_consumers)
        - headroom_mb * MIB
        - count * ipc_bytes_per_worker
    )
    return max(0, left // count // MIB - kernel_overhead_mb)


# ---------------------------------------------------------------------------- reservations
class MemoryUnavailable(Exception):
    """A worker spawn would exceed the memory envelope; nothing was started."""


class MemoryEnvelope:
    """Atomic worker-memory reservations against a validated plan (thread-safe).

    ``reserve`` is all-or-nothing under a lock, so concurrent spawns never reserve the same
    remaining memory. A reservation is released only when its process has been reaped (the
    pool calls ``release`` after ``wait()`` returns), so a replacement never overlaps the memory
    of a worker that is still exiting. ``service_check`` (Linux) re-measures the service side
    before each spawn.
    """

    def __init__(
        self,
        plan: EnvelopePlan,
        *,
        limiting_dir: str | None,
        live_worker_pids: list[object] | None = None,
    ) -> None:
        if not plan.fits:
            raise ValueError("; ".join(plan.problems()))
        self.plan = plan
        self.capacity = plan.worker_reservations
        self.limiting_dir = limiting_dir
        self._lock = threading.Lock()
        self._held: dict[object, int] = {}
        self._pid_sources = live_worker_pids if live_worker_pids is not None else []
        self.refusals = 0
        self.service_refusals = 0
        self.peak_reserved = 0

    # pools register a callable returning their live worker pids (for the service-side check)
    def add_pid_source(self, source: object) -> None:
        self._pid_sources.append(source)

    @property
    def reserved(self) -> int:
        with self._lock:
            return sum(self._held.values())

    def held_keys(self) -> list[object]:
        with self._lock:
            return list(self._held)

    def reserve(self, key: object, nbytes: int) -> None:
        if not self.service_check():
            with self._lock:
                self.service_refusals += 1
            raise MemoryUnavailable("the service has outgrown its memory reserve")
        with self._lock:
            if key in self._held:
                raise ValueError("duplicate reservation key")
            used = sum(self._held.values())
            if used + nbytes > self.capacity:
                self.refusals += 1
                raise MemoryUnavailable(
                    "worker memory envelope exhausted "
                    f"({used // MIB} + {nbytes // MIB} > {self.capacity // MIB} MiB)"
                )
            self._held[key] = nbytes
            self.peak_reserved = max(self.peak_reserved, used + nbytes)

    def release(self, key: object) -> None:
        with self._lock:
            self._held.pop(key, None)

    def service_side_bytes(self) -> int | None:
        """Cgroup unreclaimable usage minus the live workers' resident memory (Linux)."""
        if self.limiting_dir is None:
            return None
        used = cgroup_unreclaimable_bytes(self.limiting_dir)
        if used is None:
            return None
        workers = 0
        for src in self._pid_sources:
            for pid in src():  # type: ignore[operator]
                workers += process_rss_bytes(pid) or 0
        return max(0, used - workers)

    def service_check(self) -> bool:
        """False when the service side (service, its buffers and other consumers in the scope)
        has outgrown what the plan set aside for it. Unmeasurable: True only off Linux."""
        side = self.service_side_bytes()
        if side is None:
            return self.limiting_dir is None or not sys.platform.startswith("linux")
        p = self.plan
        return side <= p.service_reserve + p.other_consumers + p.ipc_buffers
