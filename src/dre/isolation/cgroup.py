"""Optional delegated worker cgroup (strict, Linux cgroup v2; ADR-0035, final consolidation §4-§6).

ADR-0033's strict memory envelope admits a configuration only if the workers, at their
``RLIMIT_AS`` limits, fit under the service's cgroup ceiling. It is admission, not kernel
isolation: the workers and the service share one ``memory.max``. With this opt-in mode the
workers of one engine (parser and stage pools) run in a child cgroup of their own, with its own
``memory.max``, so a memory OOM caused by workers is resolved by the kernel **inside that group**:
it kills a worker, never the service, which stays outside the group.

The operator provides the delegation; DRE never changes host settings:

- ``worker_cgroup_path`` names a cgroup v2 directory **D** delegated to the service's user (for
  example systemd ``Delegate=yes`` on the unit, or an operator ``chown``);
- the service process runs in a leaf **below D** (not in D itself), because moving a worker from
  the service's cgroup into the worker group needs write access to their common ancestor;
- ``memory`` is enabled in ``D/cgroup.subtree_control``.

At start-up :meth:`WorkerCgroup.prepare` validates all of this, fails closed with an explicit
reason, and creates one group per engine, ``D/dre-workers-<pid>-<random>``, with an exclusive
``mkdir``. It writes ``memory.max`` (and ``memory.swap.max`` 0 where the file exists) only in that
group, and reads them back.

Placement: a worker joins the group itself (``--cgroup-procs``) as the first thing it does, before
it imports a parser or reads any frame. Only interpreter start-up runs outside the group, and no
untrusted input does. The supervisor then checks ``/proc/<pid>/cgroup`` before the worker is
used, and discards it otherwise.

Workers cannot change their own limits or leave the group: delegated mode requires ``strict``,
whose system-call filter (ADR-0025) denies ``open``/``openat``/``chmod``/``mkdir`` once start-up
is done, and the join descriptor is closed before the filter is installed. Other engine instances
use other groups, which DRE never touches. Same-user service instances are trusted code; separate
users give OS-enforced separation.

What this is **not**: protection of the service against its own memory growth. Service-side
memory stays under the strict envelope's admission and per-spawn check (ADR-0033). A worker cgroup
also does not limit CPU; CPU stays with the supervisor and ``RLIMIT_CPU``.
"""

from __future__ import annotations

import contextlib
import os
import secrets
import sys
import threading
import time
from dataclasses import dataclass, field

MIB = 1024 * 1024
CGROUP_ROOT = "/sys/fs/cgroup"
GROUP_PREFIX = "dre-workers-"
MIN_GROUP_MB = 64


class CgroupUnavailable(RuntimeError):
    """Delegated worker containment was requested but cannot be provided (fail closed)."""


def proc_cgroup_path(pid: int | str = "self") -> str | None:
    """The cgroup v2 path of ``pid`` relative to the cgroup root (``0::`` line), or None."""
    try:
        with open(f"/proc/{pid}/cgroup", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("0::"):
                    return line[3:].strip() or "/"
    except OSError:
        return None
    return None


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read().strip()


def _write(path: str, value: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(value)


def _mkdir(path: str) -> None:
    os.mkdir(path, 0o755)  # exclusive: fails if the name exists


def _rmdir(path: str) -> None:
    os.rmdir(path)  # cgroupfs removes an empty group together with its interface files


def _under(child: str, parent: str) -> bool:
    child, parent = child.rstrip("/") or "/", parent.rstrip("/") or "/"
    return child == parent or child.startswith(parent + "/") or parent == "/"


def read_events(group_dir: str) -> dict[str, int]:
    """``memory.events`` of a group (``oom``, ``oom_kill``, ``max``, ...); empty if unreadable."""
    out: dict[str, int] = {}
    try:
        for line in _read(os.path.join(group_dir, "memory.events")).splitlines():
            k, _, v = line.partition(" ")
            if v.strip().isdigit():
                out[k] = int(v)
    except OSError:
        pass
    return out


@dataclass
class WorkerCgroup:
    """One engine's worker group: ``path`` (absolute) and ``rel`` (as in ``/proc/<pid>/cgroup``)."""

    path: str
    rel: str
    memory_max: int
    ancestor_ceiling: int | None
    delegated: str
    closed: bool = False
    _ooms_claimed: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def procs_path(self) -> str:
        return os.path.join(self.path, "cgroup.procs")

    # ------------------------------------------------------------------ set-up
    @classmethod
    def prepare(
        cls,
        delegated: str,
        *,
        memory_max_bytes: int,
        worker_budget_bytes: int | None,
        root: str = CGROUP_ROOT,
        own_cgroup: str | None = None,
        euid: int | None = None,
        platform: str | None = None,
    ) -> WorkerCgroup:
        """Validate the operator's delegation and create this engine's group. Raises
        :class:`CgroupUnavailable` with the reason; leaves nothing behind on failure."""
        plat = platform or sys.platform
        if not plat.startswith("linux"):
            raise CgroupUnavailable(f"delegated worker cgroups need Linux cgroup v2; this is {plat}")
        if not os.path.isabs(delegated):
            raise CgroupUnavailable(f"worker_cgroup_path must be absolute: {delegated!r}")
        root = os.path.normpath(root)
        d = os.path.normpath(delegated)
        if os.path.realpath(d) != d:
            raise CgroupUnavailable(f"worker_cgroup_path must not contain symbolic links: {d}")
        if not _under(d, root) or d == root:
            raise CgroupUnavailable(f"worker_cgroup_path must be a cgroup below {root}: {d}")
        if not os.path.exists(os.path.join(root, "cgroup.controllers")):
            raise CgroupUnavailable(f"{root} is not a cgroup v2 hierarchy (no cgroup.controllers)")
        if not os.path.isdir(d) or not os.path.exists(os.path.join(d, "cgroup.procs")):
            raise CgroupUnavailable(f"no delegated cgroup at {d} (directory or cgroup.procs missing)")
        uid = os.geteuid() if euid is None else euid
        for f in (d, os.path.join(d, "cgroup.procs"), os.path.join(d, "cgroup.subtree_control")):
            try:
                st = os.stat(f)
            except OSError as exc:
                raise CgroupUnavailable(f"cannot inspect {f}: {exc.strerror}") from None
            if st.st_uid != uid:
                raise CgroupUnavailable(
                    f"{f} is owned by uid {st.st_uid}, not by this service (uid {uid}): the subtree is "
                    "not delegated to this deployment"
                )
        if not os.access(d, os.W_OK) or not os.access(os.path.join(d, "cgroup.procs"), os.W_OK):
            raise CgroupUnavailable(f"{d} or its cgroup.procs is not writable: not delegated")
        try:
            controllers = _read(os.path.join(d, "cgroup.controllers")).split()
            subtree = _read(os.path.join(d, "cgroup.subtree_control")).split()
        except OSError as exc:
            raise CgroupUnavailable(f"cannot read the controllers of {d}: {exc.strerror}") from None
        if "memory" not in controllers:
            raise CgroupUnavailable(f"the memory controller is not available in {d}")
        if "memory" not in subtree:
            raise CgroupUnavailable(
                f"memory is not enabled in {d}/cgroup.subtree_control; the operator must enable it "
                "(DRE does not change it)"
            )
        own = own_cgroup if own_cgroup is not None else proc_cgroup_path()
        if own is None:
            raise CgroupUnavailable("this process's cgroup v2 path is unreadable")
        own_abs = os.path.normpath(os.path.join(root, own.lstrip("/")))
        if own_abs == d or not _under(own_abs, d):
            raise CgroupUnavailable(
                f"the service runs in {own_abs}; it must run in a leaf below {d} (not in it), so "
                "workers can be moved into a sibling group"
            )
        ceiling = cls._ancestor_ceiling(d, root)
        if memory_max_bytes < MIN_GROUP_MB * MIB:
            raise CgroupUnavailable(f"worker_cgroup_memory_mb must be at least {MIN_GROUP_MB}")
        if ceiling is not None and memory_max_bytes > ceiling:
            raise CgroupUnavailable(
                f"worker_cgroup_memory_mb ({memory_max_bytes // MIB} MiB) exceeds the effective "
                f"ancestor ceiling ({ceiling // MIB} MiB)"
            )
        if worker_budget_bytes is not None and memory_max_bytes > worker_budget_bytes:
            raise CgroupUnavailable(
                f"worker_cgroup_memory_mb ({memory_max_bytes // MIB} MiB) exceeds the worker share "
                f"the strict envelope admitted ({worker_budget_bytes // MIB} MiB)"
            )
        name = f"{GROUP_PREFIX}{os.getpid()}-{secrets.token_hex(4)}"
        path = os.path.join(d, name)
        try:
            _mkdir(path)  # exclusive: never adopts another instance's group
        except OSError as exc:
            raise CgroupUnavailable(f"cannot create {path}: {exc.strerror}") from None
        g = cls(
            path=path,
            rel="/" + os.path.relpath(path, root),
            memory_max=memory_max_bytes,
            ancestor_ceiling=ceiling,
            delegated=d,
        )
        try:
            _write(os.path.join(path, "memory.max"), str(memory_max_bytes))
            if _read(os.path.join(path, "memory.max")) != str(memory_max_bytes):
                raise CgroupUnavailable(f"{path}/memory.max did not take the configured value")
            swap = os.path.join(path, "memory.swap.max")
            if os.path.exists(swap):
                _write(swap, "0")  # the ceiling bounds memory, not memory plus swap
            if _read(os.path.join(path, "cgroup.type")) not in ("domain",):
                raise CgroupUnavailable(f"{path} is not a domain cgroup")
        except CgroupUnavailable:
            g.close()
            raise
        except OSError as exc:
            g.close()
            raise CgroupUnavailable(f"cannot configure {path}: {exc.strerror}") from None
        return g

    @staticmethod
    def _ancestor_ceiling(d: str, root: str) -> int | None:
        """Tightest ``memory.max`` over D and its ancestors; an unreadable level fails closed."""
        best: int | None = None
        cur = d
        while _under(cur, root) and cur != root:
            f = os.path.join(cur, "memory.max")
            try:
                raw = _read(f)
            except FileNotFoundError:
                raw = "max"
            except OSError as exc:
                raise CgroupUnavailable(f"ancestor ceiling unknown: {f}: {exc.strerror}") from None
            if raw.isdigit():
                best = int(raw) if best is None else min(best, int(raw))
            elif raw != "max":
                raise CgroupUnavailable(f"ancestor ceiling unknown: {f} reads {raw!r}")
            cur = os.path.dirname(cur)
        return best

    # ------------------------------------------------------------------ runtime
    def contains(self, pid: int) -> bool:
        return proc_cgroup_path(pid) == self.rel

    def events(self) -> dict[str, int]:
        return read_events(self.path)

    def claim_oom_kill(self) -> bool:
        """True once per OOM kill the group's ``memory.events`` recorded and nobody has claimed
        yet. Shared by the parser and stage pools, so two workers killed in one OOM episode are
        both attributed, and none twice."""
        with self._lock:
            if self.events().get("oom_kill", 0) > self._ooms_claimed:
                self._ooms_claimed += 1
                return True
            return False

    def usage(self) -> dict[str, int | None]:
        def num(name: str) -> int | None:
            try:
                v = _read(os.path.join(self.path, name))
            except OSError:
                return None
            return int(v) if v.isdigit() else None

        return {"memory.current": num("memory.current"), "memory.peak": num("memory.peak")}

    def pids(self) -> list[int]:
        """Processes in the group. Only positive pids other than this process: a kill fallback
        must never signal a process group (pid 0 or negative) or the service itself."""
        try:
            raw = [int(x) for x in _read(self.procs_path).split()]
        except (OSError, ValueError):
            return []
        return [x for x in raw if x > 0 and x != os.getpid()]

    def close(self, wait_s: float = 5.0) -> list[int]:
        """Kill anything left in the group (``cgroup.kill``), wait until it is empty and remove
        it. Returns the pids still present (empty on success). Idempotent."""
        if self.closed:
            return []
        left = self.pids()
        if left:
            kill = os.path.join(self.path, "cgroup.kill")
            with contextlib.suppress(OSError):
                if os.path.exists(kill):
                    _write(kill, "1")
                else:  # kernels before 5.14: signal each process in our own group
                    for pid in left:  # positive and not this process (``pids``)
                        with contextlib.suppress(OSError):
                            os.kill(pid, 9)
            deadline = time.monotonic() + wait_s
            while self.pids() and time.monotonic() < deadline:
                time.sleep(0.02)
            left = self.pids()
        if not left:
            with contextlib.suppress(OSError):
                _rmdir(self.path)
            self.closed = not os.path.exists(self.path)
        return left


def join(procs_path: str) -> str | None:
    """Worker side: move this process into the group (before any untrusted input). Returns its
    new cgroup path, or None on failure (the worker then exits and is reported as a start
    failure). The descriptor is closed before the system-call filter is installed."""
    try:
        with open(procs_path, "w", encoding="ascii") as fh:
            fh.write("0")
    except OSError:
        return None
    return proc_cgroup_path()
