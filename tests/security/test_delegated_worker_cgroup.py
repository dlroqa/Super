"""ADR-0035: optional delegated worker cgroup (final consolidation directive §4-§6).

These tests run the validation, the group lifecycle and the supervisor's membership check
against a **simulated** cgroup tree (a temporary directory). They show the logic fails closed.
They do **not** show kernel-level containment: mock tests cannot (§6). The real-kernel check is
``scripts/delegated_cgroup_check.py``, run by the CI ``delegated-cgroup`` job on a runner where
the job, acting as the operator, delegates a cgroup v2 subtree.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from dre.config.settings import IsolationConfig
from dre.isolation import cgroup as cg
from dre.isolation.cgroup import CgroupUnavailable, WorkerCgroup
from dre.isolation.envelope import MIB, MemoryEnvelope, WorkerClass, plan_envelope
from dre.isolation.limits import capabilities
from dre.isolation.pool import IsolationError, IsolationUnavailable, WorkerPool

CAPS = capabilities()
strict_only = pytest.mark.skipif(not CAPS.strict_available, reason="strict isolation is Linux only")
not_root = pytest.mark.skipif(
    hasattr(os, "geteuid") and os.geteuid() == 0, reason="root ignores file permissions"
)
UID = os.geteuid() if hasattr(os, "geteuid") else 0


def _tree(
    tmp: Path,
    *,
    subtree: str = "memory pids",
    controllers: str = "cpu memory pids",
    d_max: str = "max",
    parent_max: str | None = "2147483648",
) -> tuple[str, str]:
    """root/ (hierarchy), root/ops.slice (operator, memory.max), root/ops.slice/dre (delegated D),
    root/ops.slice/dre/service (the service's leaf). Returns (root, D)."""
    if sys.platform.startswith("win"):
        pytest.skip(
            "cgroup v2 paths are POSIX; Windows is refused at the platform check "
            "(test_this_platform_refuses_unless_linux)"
        )
    root = tmp / "cg"
    d = root / "ops.slice" / "dre"
    (d / "service").mkdir(parents=True)
    (root / "cgroup.controllers").write_text("cpu memory pids\n")
    if parent_max is not None:
        (root / "ops.slice" / "memory.max").write_text(parent_max + "\n")
    (d / "cgroup.procs").write_text("")
    (d / "cgroup.controllers").write_text(controllers + "\n")
    (d / "cgroup.subtree_control").write_text(subtree + "\n")
    (d / "memory.max").write_text(d_max + "\n")
    return str(root), str(d)


@pytest.fixture
def kernel_mkdir(monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    """mkdir in the simulated tree also creates the interface files the kernel would."""

    def mk(path: str) -> None:
        os.mkdir(path)
        for name, val in (
            ("cgroup.procs", ""),
            ("cgroup.type", "domain"),
            ("memory.max", "max"),
            ("memory.swap.max", "max"),
            ("memory.events", "low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\n"),
        ):
            Path(path, name).write_text(val + ("\n" if val else ""))

    monkeypatch.setattr(cg, "_mkdir", mk)
    monkeypatch.setattr(cg, "_rmdir", _kernel_rmdir)


def _kernel_rmdir(path: str) -> None:
    """cgroupfs removes a group whose only entries are interface files; a plain directory does
    not, so the simulation removes them (and refuses, like the kernel, while processes remain)."""
    if Path(path, "cgroup.procs").exists() and Path(path, "cgroup.procs").read_text().strip():
        raise OSError(16, "Device or resource busy")
    import shutil

    shutil.rmtree(path)


def _prepare(root: str, d: str, mb: int = 256, budget_mb: int | None = 1024, **kw):  # type: ignore[no-untyped-def]
    kw.setdefault("own_cgroup", "/ops.slice/dre/service")
    kw.setdefault("euid", UID)
    kw.setdefault("platform", "linux")
    return WorkerCgroup.prepare(
        d,
        memory_max_bytes=mb * MIB,
        worker_budget_bytes=None if budget_mb is None else budget_mb * MIB,
        root=root,
        **kw,
    )


# ------------------------------------------------------------------ valid delegation
def test_valid_delegation_creates_a_bounded_group(tmp_path: Path, kernel_mkdir) -> None:  # type: ignore[no-untyped-def]
    root, d = _tree(tmp_path)
    g = _prepare(root, d)
    assert os.path.dirname(g.path) == d and os.path.basename(g.path).startswith("dre-workers-")
    assert g.rel == "/ops.slice/dre/" + os.path.basename(g.path)
    assert Path(g.path, "memory.max").read_text() == str(256 * MIB)
    assert Path(g.path, "memory.swap.max").read_text() == "0"
    assert g.ancestor_ceiling == 2 * 1024 * MIB  # the operator's ops.slice limit
    assert g.procs_path == os.path.join(g.path, "cgroup.procs")
    assert g.close() == [] and not os.path.exists(g.path) and g.closed
    assert g.close() == []  # idempotent


def test_concurrent_instances_get_separate_groups(tmp_path: Path, kernel_mkdir) -> None:  # type: ignore[no-untyped-def]
    root, d = _tree(tmp_path)
    a, b = _prepare(root, d), _prepare(root, d)
    assert a.path != b.path
    a.close()
    assert os.path.isdir(b.path)  # closing one instance never touches another's group
    b.close()


# ------------------------------------------------------------------ refusals (fail closed)
def test_missing_delegation(tmp_path: Path) -> None:
    root, d = _tree(tmp_path)
    with pytest.raises(CgroupUnavailable, match="no delegated cgroup"):
        _prepare(root, d + "-absent")


def test_not_owned_by_this_service(tmp_path: Path) -> None:
    root, d = _tree(tmp_path)
    with pytest.raises(CgroupUnavailable, match="not delegated to this deployment"):
        _prepare(root, d, euid=UID + 4242)


@not_root
def test_unwritable_delegation(tmp_path: Path) -> None:
    root, d = _tree(tmp_path)
    os.chmod(os.path.join(d, "cgroup.procs"), 0o444)
    try:
        with pytest.raises(CgroupUnavailable, match="not writable"):
            _prepare(root, d)
    finally:
        os.chmod(os.path.join(d, "cgroup.procs"), 0o644)


@not_root
def test_unreadable_controllers(tmp_path: Path) -> None:
    root, d = _tree(tmp_path)
    f = os.path.join(d, "cgroup.controllers")
    os.chmod(f, 0)
    try:
        with pytest.raises(CgroupUnavailable, match="cannot read the controllers"):
            _prepare(root, d)
    finally:
        os.chmod(f, 0o644)


def test_memory_controller_missing_or_not_enabled(tmp_path: Path) -> None:
    root, d = _tree(tmp_path, controllers="cpu pids", subtree="pids")
    with pytest.raises(CgroupUnavailable, match="memory controller is not available"):
        _prepare(root, d)
    root2, d2 = _tree(tmp_path / "b", subtree="pids")
    with pytest.raises(CgroupUnavailable, match="DRE does not change it"):
        _prepare(root2, d2)


@not_root
def test_unreadable_ancestor_ceiling(tmp_path: Path) -> None:
    root, d = _tree(tmp_path)
    f = os.path.join(root, "ops.slice", "memory.max")
    os.chmod(f, 0)
    try:
        with pytest.raises(CgroupUnavailable, match="ancestor ceiling unknown"):
            _prepare(root, d)
    finally:
        os.chmod(f, 0o644)


def test_garbage_ancestor_ceiling(tmp_path: Path) -> None:
    root, d = _tree(tmp_path, parent_max="lots")
    with pytest.raises(CgroupUnavailable, match="ancestor ceiling unknown"):
        _prepare(root, d)


def test_insufficient_ancestor_capacity(tmp_path: Path) -> None:
    root, d = _tree(tmp_path, d_max=str(192 * MIB))
    with pytest.raises(CgroupUnavailable, match="exceeds the effective ancestor ceiling"):
        _prepare(root, d, mb=256)


def test_group_must_fit_the_admitted_envelope(tmp_path: Path) -> None:
    root, d = _tree(tmp_path)
    with pytest.raises(CgroupUnavailable, match="worker share the strict envelope admitted"):
        _prepare(root, d, mb=900, budget_mb=800)


def test_group_too_small(tmp_path: Path) -> None:
    root, d = _tree(tmp_path)
    with pytest.raises(CgroupUnavailable, match="at least"):
        _prepare(root, d, mb=16)


@pytest.mark.parametrize(
    ("own", "why"),
    [("/ops.slice/dre", "must run in a leaf below"), ("/system.slice/x", "must run in a leaf below")],
)
def test_service_must_be_in_a_leaf_below_the_delegation(tmp_path: Path, own: str, why: str) -> None:
    root, d = _tree(tmp_path)
    with pytest.raises(CgroupUnavailable, match=why):
        _prepare(root, d, own_cgroup=own)


def test_path_shape_is_validated(tmp_path: Path) -> None:
    root, d = _tree(tmp_path)
    with pytest.raises(CgroupUnavailable, match="absolute"):
        _prepare(root, "ops.slice/dre")
    with pytest.raises(CgroupUnavailable, match="below"):
        _prepare(root, root)
    with pytest.raises(CgroupUnavailable, match="below"):
        _prepare(root, str(tmp_path))
    link = os.path.join(root, "link")
    os.symlink(d, link)
    with pytest.raises(CgroupUnavailable, match="symbolic links"):
        _prepare(root, link)


@pytest.mark.parametrize("plat", ["darwin", "win32"])
def test_unsupported_platforms_refuse(plat: str) -> None:
    with pytest.raises(CgroupUnavailable, match="need Linux cgroup v2"):
        _prepare("/sys/fs/cgroup", "/sys/fs/cgroup/dre", platform=plat)


@pytest.mark.skipif(sys.platform.startswith("linux"), reason="the refusal path is for macOS and Windows")
def test_this_platform_refuses_unless_linux() -> None:
    """On the real macOS and Windows runners: the mechanism is Linux-only and refused explicitly."""
    with pytest.raises(CgroupUnavailable, match="need Linux cgroup v2"):
        WorkerCgroup.prepare("/sys/fs/cgroup/dre", memory_max_bytes=256 * MIB, worker_budget_bytes=None)


def test_not_a_cgroup2_hierarchy(tmp_path: Path) -> None:
    root, d = _tree(tmp_path)
    os.unlink(os.path.join(root, "cgroup.controllers"))
    with pytest.raises(CgroupUnavailable, match="not a cgroup v2 hierarchy"):
        _prepare(root, d)


def test_failed_configuration_leaves_no_group(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root, d = _tree(tmp_path)

    def mk(path: str) -> None:  # a group whose memory.max will not take
        os.mkdir(path)
        Path(path, "cgroup.type").write_text("domain\n")

    monkeypatch.setattr(cg, "_mkdir", mk)
    monkeypatch.setattr(cg, "_rmdir", _kernel_rmdir)
    monkeypatch.setattr(
        cg, "_write", lambda p, v: None if p.endswith("memory.max") else Path(p).write_text(v)
    )
    with pytest.raises(CgroupUnavailable):
        _prepare(root, d)
    assert [n for n in os.listdir(d) if n.startswith("dre-workers-")] == []


# ------------------------------------------------------------------ configuration
@pytest.mark.parametrize(
    ("upd", "why"),
    [
        ({"mode": "process"}, "needs mode strict"),
        ({"mode": "off"}, "needs mode strict"),
        ({"service_memory_ceiling": "optional"}, "service_memory_ceiling"),
        ({"worker_cgroup_path": None}, "worker_cgroup_path"),
        ({"worker_cgroup_memory_mb": None}, "worker_cgroup_memory_mb"),
    ],
)
def test_invalid_configuration_is_refused(upd: dict[str, object], why: str) -> None:
    base: dict[str, object] = {
        "mode": "strict",
        "worker_cgroup": "delegated",
        "worker_cgroup_path": "/sys/fs/cgroup/dre",
        "worker_cgroup_memory_mb": 512,
    }
    with pytest.raises(ValidationError, match=why):
        IsolationConfig(**{**base, **upd})
    with pytest.raises(ValidationError):
        IsolationConfig(**{**base, "worker_cgroup_memory_mb": 1})  # below the minimum


def test_default_is_off() -> None:
    c = IsolationConfig()
    assert c.worker_cgroup == "off" and c.worker_cgroup_path is None


def test_pool_refuses_a_group_without_strict(tmp_path: Path, kernel_mkdir) -> None:  # type: ignore[no-untyped-def]
    root, d = _tree(tmp_path)
    g = _prepare(root, d)
    try:
        with pytest.raises(IsolationUnavailable, match="needs strict"):
            WorkerPool(size=1, memory_mb=256, cgroup=g)
    finally:
        g.close()


# ------------------------------------------------------------------ supervisor checks
def _envelope() -> MemoryEnvelope:
    plan = plan_envelope(
        ceiling=4096 * MIB,
        workers=(WorkerClass("parser", 2, 512),),
        service_reserve_mb=1024,
        kernel_overhead_mb=16,
        headroom_mb=16,
        ipc_bytes_per_worker=48 * MIB,
        fetch_buffer_bytes=0,
        service_rss=0,
        other_consumers=0,
    )
    return MemoryEnvelope(plan, limiting_dir=None)


@strict_only
@pytest.mark.anyio
async def test_unconfirmed_membership_is_a_start_failure(tmp_path: Path, kernel_mkdir) -> None:  # type: ignore[no-untyped-def]
    """The worker can write the simulated cgroup.procs, but the kernel did not move it: the
    supervisor's own /proc check refuses it. No worker is used outside the group, none is left
    running and its memory reservation is released."""
    root, d = _tree(tmp_path)
    g = _prepare(root, d)
    env = _envelope()
    pool = WorkerPool(size=1, memory_mb=512, strict=True, envelope=env, cgroup=g, test_hooks=True)
    try:
        with pytest.raises(IsolationError) as ei:
            await pool.run("_sleep", {"seconds": 0}, cpu_s=1, wall_s=10, queue_s=10)
        assert ei.value.kind == "start_failed"
        assert pool.stats["cgroup_unconfirmed"] == 1
        assert pool.live_pids == [] and env.reserved == 0
    finally:
        await pool.aclose()
        g.close()


@strict_only
@pytest.mark.anyio
async def test_worker_that_cannot_join_is_a_start_failure(tmp_path: Path, kernel_mkdir) -> None:  # type: ignore[no-untyped-def]
    root, d = _tree(tmp_path)
    g = _prepare(root, d)
    env = _envelope()
    os.unlink(g.procs_path)
    os.mkdir(g.procs_path)  # opening it for writing fails in the worker: exit before any input
    pool = WorkerPool(size=1, memory_mb=512, strict=True, envelope=env, cgroup=g)
    try:
        with pytest.raises(IsolationError) as ei:
            await pool.run(
                "html", {"html": "<p>x</p>", "url": "https://a.example/"}, cpu_s=1, wall_s=10, queue_s=10
            )
        assert ei.value.kind == "start_failed"
        assert pool.live_pids == [] and env.reserved == 0
    finally:
        await pool.aclose()
        os.rmdir(g.procs_path)
        g.close()


class _FakeGroup:
    """Duck-typed group whose OOM counter moves, using the real claim logic."""

    procs_path = "/nonexistent"
    rel = "/x"

    def __init__(self) -> None:
        self.oom_kill = 0
        self._ooms_claimed = 0
        self._lock = __import__("threading").Lock()

    def events(self) -> dict[str, int]:
        return {"oom_kill": self.oom_kill}

    claim_oom_kill = WorkerCgroup.claim_oom_kill


def _bare_pool(grp: object) -> WorkerPool:
    from collections import Counter, deque

    pool = WorkerPool.__new__(WorkerPool)  # only the classification state is needed
    pool.cgroup = grp  # type: ignore[assignment]
    pool._live, pool._idle, pool._unreaped = set(), [], []
    pool._failures = deque()
    pool.stats = Counter()
    pool.envelope = None
    pool.reap_timeout_s = 1.0
    return pool


class _Proc:
    returncode = -9

    async def wait(self) -> int:
        return -9

    def kill(self) -> None:
        pass

    async def aclose(self) -> None:
        pass


def _killed_worker():  # type: ignore[no-untyped-def]
    from dre.isolation.pool import _Worker

    return _Worker(_Proc(), None, pid=1)  # type: ignore[arg-type]


@pytest.mark.anyio
async def test_group_oom_kill_is_reported_as_memory_limit() -> None:
    grp = _FakeGroup()
    pool = _bare_pool(grp)
    assert await pool._death(_killed_worker()) == "killed"  # SIGKILL without a group OOM
    grp.oom_kill = 1
    assert await pool._death(_killed_worker()) == "memory_limit"  # the group's OOM killer
    assert await pool._death(_killed_worker()) == "killed"  # each kill is claimed once


@pytest.mark.anyio
async def test_two_kills_in_one_episode_across_pools_are_both_memory_limit() -> None:
    """Regression (ci 48225627771): the first death consumed the whole counter delta, so the
    second worker killed in the same OOM episode was reported as ``killed``."""
    grp = _FakeGroup()
    parser, stage = _bare_pool(grp), _bare_pool(grp)  # both pools share the group's counter
    grp.oom_kill = 2
    assert await parser._death(_killed_worker()) == "memory_limit"
    assert await stage._death(_killed_worker()) == "memory_limit"
    assert await parser._death(_killed_worker()) == "killed"


def test_engine_refuses_delegated_without_strict_even_unvalidated() -> None:
    """Settings built without validation (model_copy) must not silently drop the requested
    containment: the engine re-checks (no silent fallback, directive §4)."""
    from dre.config.settings import load_settings
    from dre.orchestration.factory import create_engine

    s = load_settings(cache__enabled=False)
    d = s.defaults
    for mode in ("process", "off"):
        iso = d.isolation.model_copy(
            update={
                "mode": mode,
                "worker_cgroup": "delegated",
                "worker_cgroup_path": "/sys/fs/cgroup/x",
                "worker_cgroup_memory_mb": 256,
            }
        )
        bad = s.model_copy(update={"defaults": d.model_copy(update={"isolation": iso})})
        with pytest.raises(IsolationUnavailable, match="needs mode strict"):
            create_engine(
                bad, backend="fixture", fixture_dir=Path(__file__).parents[1] / "fixtures" / "corpus"
            )


def test_kill_fallback_never_signals_a_process_group_or_the_service(
    tmp_path: Path,
    kernel_mkdir,
    monkeypatch: pytest.MonkeyPatch,  # type: ignore[no-untyped-def]
) -> None:
    """Regression (found while testing): a bogus "0" in cgroup.procs made the pre-5.14 kill
    fallback call os.kill(0, 9), which signals the whole process group."""
    root, d = _tree(tmp_path)
    g = _prepare(root, d)
    Path(g.procs_path).write_text(f"0\n-1\n{os.getpid()}\n")
    killed: list[int] = []
    monkeypatch.setattr(cg.os, "kill", lambda pid, sig: killed.append(pid))
    assert g.pids() == []
    g.close(wait_s=0.1)
    assert killed == []
