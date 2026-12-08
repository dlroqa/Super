"""Parser sandbox boundary tests (ADR-0025, V05 §17-§18).

Controlled probes run inside real extraction workers. Expectations follow
``capabilities().syscall_filter``: the OS-enforced system-call boundary is asserted on Linux
x86_64/aarch64 only; elsewhere the tests are skipped with the reason, and KNOWN_LIMITATIONS says
those platforms have no such boundary. Resource-limit, cancellation and shutdown boundaries are
covered in ``tests/security/test_isolation.py``.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import anyio
import pytest

from dre.isolation import pool as pool_mod
from dre.isolation import sandbox
from dre.isolation.limits import capabilities
from dre.isolation.pool import IsolationError, IsolationUnavailable, WorkerPool

CAPS = capabilities()
HTML = "<html><body><article><p>" + "Quillon 4.2 shipped in June 2025. " * 6 + "</p></article></body></html>"
needs_filter = pytest.mark.skipif(
    not CAPS.syscall_filter, reason=f"no system-call filter on {sys.platform} (documented limitation)"
)


def _pool(**kw: object) -> WorkerPool:
    return WorkerPool(test_hooks=True, **{"size": 1, "memory_mb": 512, **kw})  # type: ignore[arg-type]


async def _probe(pool: WorkerPool, what: str, **extra: object) -> str:
    res, _ = await pool.run("_probe", {"what": what, **extra}, cpu_s=2, wall_s=20, queue_s=5)
    return str(res["text"])


def test_filter_program_is_well_formed_for_every_supported_arch() -> None:
    for machine in ("x86_64", "aarch64"):
        prog = sandbox.build_filter(machine, pid=4242)
        assert len(prog) < 4096  # BPF_MAXINSNS
        assert prog[0] == (0x20, 0, 0, 4)  # load arch first: foreign ABIs are killed
        assert prog[2] == (0x06, 0, 0, 0x80000000)
        for _code, jt, jf, _k in prog:
            assert 0 <= jt <= 255 and 0 <= jf <= 255
        assert prog[-1][0] == 0x06  # ends in a return
    assert sandbox.supported("x86_64", "linux") and sandbox.supported("aarch64", "linux")
    assert not sandbox.supported("x86_64", "darwin") and not sandbox.supported("riscv64", "linux")


def test_strict_needs_the_filter() -> None:
    from dre.isolation.limits import capabilities as caps

    assert not caps("darwin").strict_available and not caps("win32").strict_available
    if not CAPS.syscall_filter:
        with pytest.raises(IsolationUnavailable):
            WorkerPool(strict=True)


@needs_filter
@pytest.mark.anyio
async def test_worker_reports_sandbox_applied_and_still_extracts() -> None:
    pool = _pool(strict=True)
    try:
        await pool.start(1)
        (w,) = pool._live
        for k in pool_mod.STRICT_REQUIRED:
            assert w.applied.get(k) is True, k
        res, _ = await pool.run(
            "html",
            {"html": HTML, "url": "https://x.example/"},
            cpu_s=2, wall_s=20, queue_s=5,
        )  # fmt: skip
        assert "Quillon 4.2" in res["text"]
    finally:
        await pool.aclose()


@pytest.fixture
def victim(tmp_path: Path) -> tuple[Path, int]:
    v = tmp_path / "user-file.txt"
    v.write_text("keep me")
    return v, v.stat().st_mode


def _intact(v: Path, mode: int) -> bool:
    made = v.parent / "made"
    moved = Path(str(v) + ".moved")
    return (
        v.read_text() == "keep me" and v.stat().st_mode == mode and not made.exists() and not moved.exists()
    )


@needs_filter
@pytest.mark.anyio
async def test_filesystem_changes_by_path_are_denied(victim: tuple[Path, int]) -> None:
    """unlink/rename/chmod/mkdir need no descriptor, so RLIMIT_NOFILE alone did not stop them."""
    v, mode = victim
    pool = _pool()
    try:
        for what in ("unlink", "rename", "chmod"):
            assert (await _probe(pool, what, path=str(v))).startswith("denied"), what
        assert (await _probe(pool, "mkdir", path=str(v.parent / "made"))).startswith("denied")
    finally:
        await pool.aclose()
    assert await anyio.to_thread.run_sync(_intact, v, mode)


@pytest.fixture
def secret(tmp_path: Path) -> Path:
    s = tmp_path / ".netrc"
    s.write_text("machine example password hunter2")
    return s


@needs_filter
@pytest.mark.anyio
async def test_reads_of_home_secrets_and_repository_files_are_denied(secret: Path) -> None:
    pool = _pool()
    try:
        for path in (str(secret), __file__, str(Path.home())):
            assert (await _probe(pool, "read", path=path)).startswith("denied"), path
    finally:
        await pool.aclose()


@needs_filter
@pytest.mark.anyio
async def test_no_socket_can_be_created_so_no_destination_is_reachable() -> None:
    """socket() itself fails: loopback, private, cloud-metadata (169.254.169.254) and public
    destinations are all unreachable, including from code that bypasses the socket module."""
    pool = _pool()
    try:
        assert (await _probe(pool, "raw_socket")).startswith("denied")
        assert (await _probe(pool, "net")).startswith("denied")
    finally:
        await pool.aclose()


@needs_filter
@pytest.mark.anyio
async def test_no_child_processes_or_signals_to_others_even_as_root() -> None:
    pool = _pool()
    try:
        # seccomp denies fork/exec regardless of uid (RLIMIT_NPROC did not bind root)
        assert (await _probe(pool, "fork")).startswith("denied")
        assert (await _probe(pool, "signal_parent")).startswith("denied")
    finally:
        await pool.aclose()


@needs_filter
@pytest.mark.anyio
async def test_strict_worker_missing_a_protection_is_discarded(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail closed: a strict worker that does not confirm every protection never serves work."""
    monkeypatch.setattr(pool_mod, "STRICT_REQUIRED", (*pool_mod.STRICT_REQUIRED, "not_a_protection"))
    pool = _pool(strict=True, max_restarts=2)
    try:
        with pytest.raises(IsolationError):
            await pool.run("_probe", {"what": "env"}, cpu_s=2, wall_s=20, queue_s=5)
        assert pool.live_pids == []
    finally:
        await pool.aclose()


def test_worker_environment_has_no_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DRE_API_TOKEN", "secret-token")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x")
    env = pool_mod.sanitized_env()
    assert "DRE_API_TOKEN" not in env and "AWS_SECRET_ACCESS_KEY" not in env and "HOME" not in env
    assert os.environ["DRE_API_TOKEN"] == "secret-token"
