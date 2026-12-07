"""Platform resource limits for extraction workers (ADR-0021, V04 §17–§19).

What is enforced, per platform:

- Hard CPU per document: ``RLIMIT_CPU`` on Linux and macOS (soft limit: SIGXCPU; hard: SIGKILL;
  1 s granularity). Windows: **none**, wall-clock kill only.
- Hard memory per worker: ``RLIMIT_AS`` on Linux (allocations fail; the worker reports or dies).
  macOS: **none** (the kernel does not enforce ``RLIMIT_AS``). Windows: **none** (job objects are
  not implemented).
- Wall-clock kill by the supervisor: every platform.
- No file writes (``RLIMIT_FSIZE`` 0) and no fork/exec (``RLIMIT_NPROC`` 0, not for root):
  Linux and macOS.
- Parent death: ``PR_SET_PDEATHSIG`` on Linux; stdin EOF everywhere.
- Sockets: ``socket.socket`` is replaced in the worker (defence in depth, not containment).

- System calls: ``no_new_privs`` and a seccomp-BPF deny-list (``sandbox.py``, ADR-0025) on Linux
  x86_64 and aarch64: no sockets, exec, fork, file opens, path-based filesystem changes or
  signals to other processes. macOS and Windows: **none**.

``strict`` isolation needs hard CPU, hard memory and the system-call filter, so it is available on
Linux x86_64/aarch64 only; elsewhere the engine refuses to start in strict mode rather than
promise a guarantee it cannot keep, and a strict worker that does not confirm every protection is
discarded (fail closed).
"""

from __future__ import annotations

import math
import os
import sys
from dataclasses import asdict, dataclass

from dre.isolation.sandbox import supported as sandbox_supported

try:  # POSIX only
    import resource
except ImportError:  # pragma: no cover - Windows
    resource = None  # type: ignore[assignment]


@dataclass(frozen=True)
class Capabilities:
    platform: str
    hard_cpu: bool
    hard_memory: bool
    wall_kill: bool
    no_file_write: bool
    no_fork: bool
    no_new_descriptors: bool
    cpu_mechanism: str
    memory_mechanism: str
    syscall_filter: bool = False

    @property
    def strict_available(self) -> bool:
        return self.hard_cpu and self.hard_memory and self.syscall_filter

    def to_dict(self) -> dict[str, object]:
        return {**asdict(self), "strict_available": self.strict_available}


def capabilities(platform: str | None = None) -> Capabilities:
    p = platform or sys.platform
    posix = resource is not None and not p.startswith("win")
    linux = p.startswith("linux")
    return Capabilities(
        platform=p,
        hard_cpu=posix,
        hard_memory=posix and linux,
        wall_kill=True,
        no_file_write=posix,
        no_fork=posix,
        no_new_descriptors=posix,
        cpu_mechanism=(
            "RLIMIT_CPU per document + /proc CPU supervisor + wall-clock kill"
            if linux
            else "RLIMIT_CPU per document + supervisor wall-clock kill"
        )
        if posix
        else "none (supervisor wall-clock kill only)",
        memory_mechanism="RLIMIT_AS per worker"
        if posix and linux
        else "none (input, output and frame size limits only)",
        syscall_filter=linux and sandbox_supported(),
    )


def apply_worker_limits(*, memory_bytes: int, cpu_hard_s: int) -> dict[str, bool]:
    """Called by the worker before it reads any untrusted input. Returns what was applied."""
    applied = {"cpu": False, "memory": False, "fsize": False, "nproc": False, "core": False}
    if resource is None:
        return applied

    def _set(name: str, key: str, soft: int, hard: int) -> None:
        lim = getattr(resource, name, None)
        if lim is None:
            return
        try:
            _cur_soft, cur_hard = resource.getrlimit(lim)
            if cur_hard != resource.RLIM_INFINITY:
                hard = min(hard, cur_hard)
                soft = min(soft, hard)
            resource.setrlimit(lim, (soft, hard))
            applied[key] = True
        except (ValueError, OSError):
            pass

    _set("RLIMIT_CPU", "cpu", cpu_hard_s, cpu_hard_s)
    if sys.platform.startswith("linux"):
        _set("RLIMIT_AS", "memory", memory_bytes, memory_bytes)
    _set("RLIMIT_FSIZE", "fsize", 0, 0)
    _set("RLIMIT_CORE", "core", 0, 0)
    return applied


def deny_new_processes() -> bool:
    """RLIMIT_NPROC 0: fork/exec fails for this user from inside the worker (not for root)."""
    if resource is None or not hasattr(resource, "RLIMIT_NPROC"):
        return False
    try:
        resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))
        return True
    except (ValueError, OSError):
        return False


def deny_new_descriptors() -> bool:
    """RLIMIT_NOFILE at the lowest free descriptor: no new file, socket or pipe can be opened.

    Descriptors already open (stdin, stdout, stderr and any the interpreter holds) stay usable;
    any ``open()``, ``socket()`` or ``pipe()`` fails with EMFILE, enforced by the kernel. This
    closes reads of local files and network use by code that bypasses the ``socket`` module
    (native code, ``_socket``). Call it last: lazy imports need descriptors too. Not on Windows.
    """
    if resource is None or not hasattr(resource, "RLIMIT_NOFILE"):
        return False
    try:
        fd = os.open(os.devnull, os.O_RDONLY)  # the lowest free descriptor number
        os.close(fd)
        resource.setrlimit(resource.RLIMIT_NOFILE, (fd, fd))
        return True
    except (ValueError, OSError):
        return False


def cpu_used_s() -> float:
    if resource is None:
        import time

        return time.process_time()
    ru = resource.getrusage(resource.RUSAGE_SELF)
    return ru.ru_utime + ru.ru_stime


def allow_document_cpu(allowance_s: float) -> bool:
    """Set the soft CPU limit to the CPU used so far plus this document's allowance.

    SIGXCPU (default action: terminate) fires when it is crossed; the hard limit set at start
    is the backstop (SIGKILL). Granularity is one second.
    """
    if resource is None:
        return False
    soft = math.ceil(cpu_used_s()) + max(1, math.ceil(allowance_s))
    _, hard = resource.getrlimit(resource.RLIMIT_CPU)
    if hard != resource.RLIM_INFINITY:
        soft = min(soft, hard)
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (soft, hard))
        return True
    except (ValueError, OSError):
        return False


def die_with_parent() -> bool:
    """Linux: SIGKILL this process when the parent dies (stdin EOF covers other platforms)."""
    if not sys.platform.startswith("linux"):
        return False
    try:
        import ctypes
        import signal

        libc = ctypes.CDLL(None, use_errno=True)
        return bool(libc.prctl(1, int(signal.SIGKILL), 0, 0, 0) == 0)  # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        return False


def service_memory_ceiling(
    proc_cgroup: str = "/proc/self/cgroup", root: str = "/sys/fs/cgroup"
) -> int | None:
    """Linux cgroup v2: the tightest ``memory.max`` (bytes) on this process's cgroup or an
    ancestor, i.e. a kernel-enforced ceiling on the whole service (container ``--memory``,
    systemd ``MemoryMax=``). None when there is none, on cgroup v1, or off Linux (ADR-0026)."""
    try:
        with open(proc_cgroup, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return None
    path = next((ln[3:] for ln in lines if ln.startswith("0::")), None)
    if path is None:
        return None
    best: int | None = None
    parts = [p for p in path.strip("/").split("/") if p]
    for i in range(len(parts), -1, -1):
        d = os.path.join(root, *parts[:i])
        try:
            with open(os.path.join(d, "memory.max"), encoding="utf-8") as fh:
                raw = fh.read().strip()
        except OSError:
            continue
        if raw.isdigit():
            best = int(raw) if best is None else min(best, int(raw))
    return best


def prefer_oom_kill() -> bool:
    """Linux: make this worker the OOM killer's first choice (``oom_score_adj`` 1000), so a
    service-level memory ceiling ends a parser, not the server. Unprivileged (raising only)."""
    if not sys.platform.startswith("linux"):
        return False
    try:
        with open("/proc/self/oom_score_adj", "w", encoding="ascii") as fh:
            fh.write("1000")
        return True
    except OSError:
        return False
