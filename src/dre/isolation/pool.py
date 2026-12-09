"""Supervisor for process-isolated extraction (ADR-0021, V04 §16–§20).

A bounded pool of reusable worker processes:

- **Queue:** at most ``size`` documents run at once. A caller waits at most ``queue_s`` for a
  slot (``queue_timeout``), and that wait is never charged as work.
- **Per-document limits:** the worker sets its soft CPU limit to "used so far + allowance"
  (hard, POSIX). The supervisor kills the worker when ``wall_s`` passes (hard, every platform).
- **Failures** are explicit kinds, never silent. A killed, crashed or misbehaving worker is
  discarded and lazily replaced. Failure-driven replacements are bounded (``max_restarts`` per
  ``restart_window_s``); beyond that, extraction fails fast with ``restart_limit``.
- **Recycling:** a worker is retired after ``max_docs_per_worker`` documents, so memory cannot
  accumulate across documents without bound.
- **Cancellation** kills the worker that runs the cancelled document (shielded), so the parse
  stops and its slot is released. ``aclose`` kills every worker and removes the working
  directory.
- **Output** is untrusted: frame size, id, field types and text length are validated.
- **Memory envelope** (strict, REG-039, ADR-0033): with a :class:`MemoryEnvelope`, each worker's
  memory (``memory_mb`` plus kernel overhead) is reserved atomically *before* it is spawned and
  released only after the process has been reaped. A spawn that does not fit fails with
  ``memory_unavailable``; nothing is started and nothing runs in-process instead.
- **Delegated worker cgroup** (strict, opt-in, ADR-0035): with a :class:`WorkerCgroup`, each
  worker joins the engine's worker group before it reads any input, and the supervisor confirms
  the membership from ``/proc/<pid>/cgroup`` before the worker is used; otherwise the worker is
  discarded (``start_failed``), never used outside the group. A worker killed by the group's OOM
  killer is reported as ``memory_limit``.
"""

from __future__ import annotations

# subprocess: spawns only our own worker module, with a fixed argv and no shell (bandit B404)
import contextlib
import os
import shutil
import signal
import subprocess  # nosec B404
import sys
import tempfile
import time
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import anyio
from anyio.abc import Process
from anyio.streams.buffered import BufferedByteReceiveStream

from dre.isolation.cgroup import WorkerCgroup
from dre.isolation.envelope import MemoryEnvelope, MemoryUnavailable
from dre.isolation.limits import capabilities
from dre.isolation.protocol import MAX_REQUEST_BYTES, MAX_RESPONSE_BYTES, FrameError, decode, encode

FAILURE_KINDS = frozenset(
    {
        "cpu_limit",
        "memory_limit",
        "wall_timeout",
        "queue_timeout",
        "crash",
        "killed",
        "malformed",
        "output_too_large",
        "input_too_large",
        "parse_error",
        "unsupported_kind",
        "restart_limit",
        "start_failed",
        "memory_unavailable",
        "closed",
    }
)
# document rejections (ADR-0022) are explicit outcomes, as stable as the document itself
DOCUMENT_REJECTIONS = frozenset(
    {
        "encrypted",
        "no_text_layer",
        "no_text",
        "signature_mismatch",
        "unsafe_xml",
        "unsafe_path",
        "archive_limits",
        "malformed_container",
        "macro_enabled",
    }
)
_WORKER_ERRORS = (
    frozenset({"parse_error", "memory_limit", "unsupported_kind", "output_too_large"}) | DOCUMENT_REJECTIONS
)


# every protection a strict worker must confirm in its hello frame, or it is discarded (ADR-0025)
STRICT_REQUIRED = ("cpu", "memory", "fsize", "nofile", "no_new_privs", "seccomp")


def proc_cpu_s(pid: int) -> float | None:
    """Linux: CPU seconds (user + system) of ``pid`` from /proc, 10 ms resolution; else None."""
    try:
        with open(f"/proc/{pid}/stat", "rb") as fh:
            raw = fh.read()
    except OSError:
        return None
    fields = raw[raw.rfind(b")") + 2 :].split()  # comm may contain spaces; fields start at state
    try:
        ticks = int(fields[11]) + int(fields[12])  # utime, stime (fields 14 and 15)
    except (IndexError, ValueError):
        return None
    return ticks / _CLK_TCK


_CLK_TCK = float(os.sysconf("SC_CLK_TCK")) if hasattr(os, "sysconf") else 100.0
CPU_SUPERVISED = sys.platform.startswith("linux") and os.path.exists(f"/proc/{os.getpid()}/stat")


class IsolationError(Exception):
    """An isolated extraction did not produce a validated result."""

    def __init__(self, kind: str, overshoot_ms: float | None = None) -> None:
        super().__init__(kind)
        self.kind = kind
        self.overshoot_ms = overshoot_ms  # cpu_limit: measured CPU beyond the allowance


class IsolationUnavailable(RuntimeError):
    """The requested isolation guarantee cannot be provided on this platform."""


@dataclass(eq=False)
class _Worker:
    proc: Process
    reader: BufferedByteReceiveStream
    pid: int
    key: object | None = None  # memory reservation (REG-039), released after reaping
    docs: int = 0
    applied: dict[str, bool] = field(default_factory=dict)


def sanitized_env() -> dict[str, str]:
    """Minimal environment: no tokens, credentials, proxies or home directory reach the worker."""
    env = {"PATH": os.defpath}
    if sys.platform.startswith("win"):
        env["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", r"C:\Windows")
    return env


class WorkerPool:
    def __init__(
        self,
        *,
        size: int = 2,
        memory_mb: int = 768,
        cpu_hard_s: int = 300,
        max_docs_per_worker: int = 50,
        max_restarts: int = 10,
        restart_window_s: float = 60.0,
        max_output_chars: int = 2_000_000,
        start_timeout_s: float = 15.0,
        strict: bool = False,
        test_hooks: bool = False,
        cpu_poll_s: float = 0.02,
        envelope: MemoryEnvelope | None = None,
        kernel_overhead_mb: int = 16,
        name: str = "parser",
        worker_args: tuple[str, ...] = (),
        cgroup: WorkerCgroup | None = None,
    ) -> None:
        self.caps = capabilities()
        if strict:
            self.require_strict()
        self.size = size
        self.memory_mb = memory_mb
        self.cpu_hard_s = cpu_hard_s
        self.max_docs_per_worker = max_docs_per_worker
        self.max_restarts = max_restarts
        self.restart_window_s = restart_window_s
        self.max_output_chars = max_output_chars
        self.start_timeout_s = start_timeout_s
        self.strict = strict
        # Linux: the supervisor kills a worker whose CPU passes its document allowance, checked
        # every ``cpu_poll_s`` (ADR-0026); RLIMIT_CPU (1 s granularity) stays as the backstop
        self.cpu_poll_s = cpu_poll_s
        self.last_cpu_overshoot_ms: float | None = None
        self._test_hooks = test_hooks
        self._sem: anyio.Semaphore | None = None  # created on first use (needs an event loop)
        self._idle: list[_Worker] = []
        self._live: set[_Worker] = set()
        self._failures: deque[float] = deque()
        self._rid = 0
        self._closed = False
        self._tmp: str | None = None  # empty working directory, created on first spawn
        self.stats: Counter[str] = Counter()
        self.last_start_ms: float | None = None
        # REG-039: memory reservations (strict). Keys are per-spawn tokens; a killed worker whose
        # exit could not be confirmed keeps its reservation in ``_unreaped`` until it is reaped
        self.envelope = envelope
        self.name = name
        self.worker_args = tuple(worker_args)
        self.reservation_bytes = (memory_mb + kernel_overhead_mb) * 1024 * 1024
        self._unreaped: list[_Worker] = []
        self._spawn_seq = 0
        self._group_ooms_seen = cgroup.events().get("oom_kill", 0) if cgroup is not None else 0
        self.reap_timeout_s = 5.0
        self.cgroup = cgroup  # ADR-0035; requires strict (enforced by the configuration)
        if cgroup is not None and not strict:
            raise IsolationUnavailable("a delegated worker cgroup needs strict isolation")
        if envelope is not None:
            envelope.add_pid_source(lambda: [w.pid for w in self._live] + [w.pid for w in self._unreaped])

    # ------------------------------------------------------------------ public
    @staticmethod
    def require_strict() -> None:
        """Raise IsolationUnavailable unless this platform provides every strict protection."""
        caps = capabilities()
        if not caps.strict_available:
            raise IsolationUnavailable(
                "strict isolation needs hard CPU and memory limits and the system-call filter; "
                f"{caps.platform} provides cpu={caps.cpu_mechanism!r}, "
                f"memory={caps.memory_mechanism!r}, syscall_filter={caps.syscall_filter}"
            )

    async def run(
        self,
        kind: str,
        payload: dict[str, Any],
        *,
        cpu_s: float,
        wall_s: float,
        queue_s: float,
        validate: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        should_start: Callable[[], bool] | None = None,
        structured: bool = False,
    ) -> tuple[dict[str, Any], float]:
        """Run one document. Returns (validated result, CPU ms to charge). Raises IsolationError.

        ``should_start`` is asked once a worker slot is held, just before dispatch: a request whose
        CPU budget was spent while this document queued is refused (``IsolationError("not_started")``)
        instead of starting new work (REG-038; the thread path checks at the same point).
        """
        if self._closed:
            raise IsolationError("closed")
        rid = self._next_id()
        try:
            frame = encode({"id": rid, "kind": kind, "cpu_s": cpu_s, **payload}, MAX_REQUEST_BYTES)
        except FrameError as exc:
            raise IsolationError("input_too_large") from exc
        sem = self._semaphore()
        try:
            with anyio.fail_after(max(0.0, queue_s)):
                await sem.acquire()
        except TimeoutError:
            self.stats["queue_timeout"] += 1
            raise IsolationError("queue_timeout") from None
        if should_start is not None and not should_start():
            sem.release()
            self.stats["not_started"] += 1
            raise IsolationError("not_started")
        w: _Worker | None = None
        t0 = time.perf_counter()
        try:
            w = self._idle.pop() if self._idle else await self._new_worker()
            over: list[float] = []
            io_err: Exception | None = None
            resp: dict[str, Any] = {}
            with anyio.move_on_after(max(0.0, wall_s)) as scope:
                async with anyio.create_task_group() as tg:
                    if CPU_SUPERVISED:
                        tg.start_soon(self._supervise_cpu, w.pid, cpu_s, over, tg.cancel_scope)
                    try:  # re-raised below: a task group would wrap it in an ExceptionGroup
                        await w.proc.stdin.send(frame)  # type: ignore[union-attr]
                        resp = await self._read(w)
                    except Exception as exc:
                        io_err = exc
                    tg.cancel_scope.cancel()
            if io_err is not None and not over:
                raise io_err
            if over:
                self.last_cpu_overshoot_ms = over[0]
                self.stats["cpu_limit"] += 1
                await self._discard(w, "cpu_limit")
                w = None
                raise IsolationError("cpu_limit", overshoot_ms=over[0])
            if scope.cancelled_caught:
                await self._discard(w, "wall_timeout")
                w = None
                raise IsolationError("wall_timeout")
            elapsed_ms = (time.perf_counter() - t0) * 1000
            result = self._check(resp, rid, validate, structured=structured)
            cpu_ms = min(max(0.0, float(resp.get("cpu_ms", 0.0))), elapsed_ms)
            if not resp.get("ok"):
                err = str(resp.get("error"))
                if err == "memory_limit":  # the worker exits itself; do not reuse it
                    await self._discard(w, "memory_limit")
                    w = None
                else:
                    await self._release(w)
                    w = None
                    self.stats[err] += 1
                raise IsolationError(err)
            await self._release(w)
            w = None
            self.stats["ok"] += 1
            return result, cpu_ms
        except (
            anyio.EndOfStream,
            anyio.IncompleteRead,
            anyio.BrokenResourceError,
            anyio.ClosedResourceError,
        ):
            if w is None:  # the stream errors above only occur while a worker is held
                raise IsolationError("crash") from None
            kind_ = await self._death(w)
            w = None
            raise IsolationError(kind_) from None
        except FrameError:
            if w is not None:
                await self._discard(w, "malformed")
                w = None
            raise IsolationError("malformed") from None
        except IsolationError as exc:
            if exc.kind == "malformed" and w is not None:
                await self._discard(w, "malformed")
                w = None
            raise
        except anyio.get_cancelled_exc_class():
            if w is not None:  # stop the parse: the computation must not outlive the caller
                with anyio.CancelScope(shield=True):
                    await self._discard(w, "cancelled")
                w = None
            raise
        finally:
            if w is not None:  # unexpected path: never leave a worker in an unknown state
                with anyio.CancelScope(shield=True):
                    await self._discard(w, "crash")
            sem.release()

    async def _supervise_cpu(
        self, pid: int, cpu_s: float, over: list[float], scope: anyio.CancelScope
    ) -> None:
        """Kill-by-cancel when the worker's CPU since dispatch exceeds ``cpu_s``.

        Enforcement latency is one poll interval plus the 10 ms /proc resolution; the overshoot
        actually observed is recorded (ADR-0026). The worker is single-threaded (RLIMIT_NPROC,
        seccomp), so its CPU grows at most one second per wall second.
        """
        base = proc_cpu_s(pid)
        if base is None:
            return
        limit = base + max(0.0, cpu_s)
        while True:
            await anyio.sleep(self.cpu_poll_s)
            now = proc_cpu_s(pid)
            if now is None:
                return
            if now > limit:
                over.append((now - limit) * 1000)
                scope.cancel()
                return

    async def start(self, n: int | None = None) -> None:
        """Pre-start workers until ``n`` (default: pool size) are live. Counts busy workers too:
        live workers never exceed the pool size, so neither do their memory reservations."""
        for _ in range(min(self.size, n or self.size) - len(self._live)):
            self._idle.append(await self._new_worker(count_failure=False))

    async def aclose(self) -> None:
        self._closed = True
        with anyio.CancelScope(shield=True):
            for w in list(self._live):
                await self._kill(w)
        self._idle.clear()
        with anyio.CancelScope(shield=True):
            await self._sweep_unreaped(wait_s=5.0)
        if self._tmp is not None:
            shutil.rmtree(self._tmp, ignore_errors=True)

    @property
    def live_pids(self) -> list[int]:
        return sorted(w.pid for w in self._live)

    @property
    def unreaped_pids(self) -> list[int]:
        return sorted(w.pid for w in self._unreaped)

    # ------------------------------------------------------------------ internals
    def _semaphore(self) -> anyio.Semaphore:
        if self._sem is None:
            self._sem = anyio.Semaphore(self.size)
        return self._sem

    def _next_id(self) -> int:
        self._rid += 1
        return self._rid

    async def _new_worker(self, *, count_failure: bool = True) -> _Worker:
        now = time.monotonic()
        while self._failures and now - self._failures[0] > self.restart_window_s:
            self._failures.popleft()
        if count_failure and len(self._failures) >= self.max_restarts:
            self.stats["restart_limit"] += 1
            raise IsolationError("restart_limit")
        key: object | None = None
        if self.envelope is not None:
            await self._sweep_unreaped(wait_s=0.0)
            self._spawn_seq += 1
            key = (self.name, id(self), self._spawn_seq)
            try:  # atomic: concurrent spawns never reserve the same remaining memory
                self.envelope.reserve(key, self.reservation_bytes)
            except MemoryUnavailable:
                self.stats["memory_unavailable"] += 1
                raise IsolationError("memory_unavailable") from None
        cmd = [
            sys.executable,
            "-I",
            "-B",
            "-X",
            "utf8",
            "-m",
            "dre.isolation.worker",
            "--memory-mb",
            str(self.memory_mb),
            "--cpu-hard-s",
            str(self.cpu_hard_s),
        ]
        if self._test_hooks:
            cmd.append("--test-hooks")
        cmd.extend(self.worker_args)
        if self.cgroup is not None:
            cmd.extend(("--cgroup-procs", self.cgroup.procs_path))
        # REG-037: no writable temp directory (read-only container without a tmpfs) or a spawn
        # failure is a start failure, reported per page, never an unhandled request error
        try:
            if self._tmp is None:
                self._tmp = tempfile.mkdtemp(prefix="dre-worker-")
            t0 = time.perf_counter()
            proc = await anyio.open_process(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=self._tmp,
                env=sanitized_env(),
            )
        except OSError:
            self.stats["start_failed"] += 1
            if key is not None:  # no process was created
                self.envelope.release(key)  # type: ignore[union-attr]
            raise IsolationError("start_failed") from None
        if proc.stdout is None or proc.stdin is None:  # cannot happen with PIPE; fail closed
            proc.kill()
            with anyio.CancelScope(shield=True), anyio.move_on_after(5.0):
                await proc.wait()
            if key is not None and proc.returncode is not None:
                self.envelope.release(key)  # type: ignore[union-attr]
            raise IsolationError("start_failed")
        w = _Worker(proc, BufferedByteReceiveStream(proc.stdout), pid=proc.pid, key=key)
        self._live.add(w)
        try:
            with anyio.fail_after(self.start_timeout_s):
                hello = await self._read(w)
        except (TimeoutError, FrameError, anyio.EndOfStream, anyio.IncompleteRead, anyio.BrokenResourceError):
            await self._discard(w, "start_failed")
            raise IsolationError("start_failed") from None
        except anyio.get_cancelled_exc_class():
            # cancelled while the worker was starting: kill and reap it now, not at pool close
            with anyio.CancelScope(shield=True):
                await self._discard(w, "cancelled")
            raise
        applied = hello.get("applied")
        if hello.get("ready") is not True or not isinstance(applied, dict):
            await self._discard(w, "start_failed")
            raise IsolationError("start_failed")
        w.applied = {str(k): bool(v) for k, v in applied.items()}
        if self.strict and not all(w.applied.get(k) for k in STRICT_REQUIRED):
            await self._discard(w, "start_failed")
            raise IsolationError("start_failed")
        if self.cgroup is not None and not (
            w.applied.get("cgroup") and hello.get("cgroup") == self.cgroup.rel and self.cgroup.contains(w.pid)
        ):  # confirmed by the supervisor, not only claimed by the worker
            self.stats["cgroup_unconfirmed"] += 1
            await self._discard(w, "start_failed")
            raise IsolationError("start_failed")
        self.last_start_ms = (time.perf_counter() - t0) * 1000
        self.stats["started"] += 1
        return w

    async def _read(self, w: _Worker) -> dict[str, Any]:
        n = int.from_bytes(await w.reader.receive_exactly(4), "big")
        if n > MAX_RESPONSE_BYTES:
            raise FrameError("response frame too large")
        return decode(await w.reader.receive_exactly(n))

    def _check(
        self,
        resp: dict[str, Any],
        rid: int,
        validate: Callable[[dict[str, Any]], dict[str, Any]] | None,
        *,
        structured: bool = False,
    ) -> dict[str, Any]:
        if resp.get("id") != rid or not isinstance(resp.get("ok"), bool):
            raise IsolationError("malformed")
        if not resp["ok"]:
            if resp.get("error") not in _WORKER_ERRORS:
                raise IsolationError("malformed")
            return {}
        if structured:  # stage results (ADR-0034): the caller's validator is the whole schema
            if validate is None:
                raise IsolationError("malformed")
            try:
                return validate(resp)
            except (TypeError, ValueError, KeyError) as exc:
                raise IsolationError("malformed") from exc
        text, title = resp.get("text"), resp.get("title")
        if not isinstance(text, str) or not isinstance(title, str):
            raise IsolationError("malformed")
        for k in ("date", "canonical"):
            if resp.get(k) is not None and not isinstance(resp.get(k), str):
                raise IsolationError("malformed")
        if len(text) > self.max_output_chars:
            raise IsolationError("output_too_large")
        out = {
            "text": text,
            "title": title[:2048],
            "date": (resp.get("date") or None) and str(resp["date"])[:64],
            "canonical": (resp.get("canonical") or None) and str(resp["canonical"])[:2048],
        }
        if validate is not None:
            try:
                out.update(validate(resp))
            except (TypeError, ValueError, KeyError) as exc:
                raise IsolationError("malformed") from exc
        return out

    async def _release(self, w: _Worker) -> None:
        w.docs += 1
        if w.docs >= self.max_docs_per_worker or self._closed:
            # recycle: a worker holds no state worth a graceful exit; kill and reap it now
            self.stats["recycled"] += 1
            with anyio.CancelScope(shield=True):
                await self._kill(w)
        else:
            self._idle.append(w)

    async def _death(self, w: _Worker) -> str:
        """The worker closed its pipe without answering: find out why, then discard it."""
        rc: int | None = None
        with anyio.move_on_after(2.0):
            rc = await w.proc.wait()
        await self._kill(w)
        kind = _classify(rc)
        if (
            kind == "killed"
            and self.cgroup is not None
            and self.cgroup.events().get("oom_kill", 0) > self._group_ooms_seen
        ):  # SIGKILL from the worker group's OOM killer (ADR-0035): a memory outcome
            kind = "memory_limit"
        if self.cgroup is not None:
            self._group_ooms_seen = self.cgroup.events().get("oom_kill", 0)
        self._failures.append(time.monotonic())
        self.stats[kind] += 1
        return kind

    async def _discard(self, w: _Worker, reason: str) -> None:
        await self._kill(w)
        if reason != "cancelled":
            self._failures.append(time.monotonic())
        self.stats[reason] += 1

    async def _kill(self, w: _Worker) -> None:
        self._live.discard(w)
        if w in self._idle:
            self._idle.remove(w)
        with contextlib.suppress(ProcessLookupError):
            w.proc.kill()
        reaped = False
        with anyio.move_on_after(self.reap_timeout_s):
            await w.proc.wait()
            reaped = True
        if reaped:
            self._release_reservation(w)
        else:  # exit not confirmed: its memory may still be charged; keep the reservation
            self.stats["unreaped"] += 1
            self._unreaped.append(w)
        with anyio.move_on_after(1.0):
            await w.proc.aclose()

    def _release_reservation(self, w: _Worker) -> None:
        if w.key is not None and self.envelope is not None:
            self.envelope.release(w.key)
            w.key = None

    async def _sweep_unreaped(self, *, wait_s: float) -> None:
        """Release reservations of killed workers whose exit has since been confirmed."""
        for w in list(self._unreaped):
            if w.proc.returncode is None and wait_s > 0:
                with anyio.move_on_after(wait_s):
                    await w.proc.wait()
            if w.proc.returncode is not None:
                self._unreaped.remove(w)
                self._release_reservation(w)


def _classify(rc: int | None) -> str:
    if rc is None:
        return "crash"
    sigxcpu = getattr(signal, "SIGXCPU", None)
    if sigxcpu is not None and rc == -int(sigxcpu):
        return "cpu_limit"
    if rc == 3:
        return "memory_limit"
    if rc == -int(getattr(signal, "SIGKILL", 9)):
        return "killed"
    return "crash"
