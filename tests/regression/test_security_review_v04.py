"""Regression tests for the v0.4 security review (docs/architecture/SECURITY_REVIEW_V04.md)."""

from __future__ import annotations

from pathlib import Path

import pytest

from dre.evidence.extraction import _trafilatura_config
from dre.isolation.limits import capabilities
from dre.isolation.pool import WorkerPool

CAPS = capabilities()


@pytest.mark.anyio
@pytest.mark.skipif(not CAPS.no_new_descriptors, reason="RLIMIT_NOFILE needs Linux or macOS")
async def test_reg027_worker_cannot_read_files_or_open_sockets() -> None:
    """A parser exploit must not read local files or reach the network through ``_socket``."""
    pool = WorkerPool(test_hooks=True, size=1, memory_mb=512)
    try:
        for what, extra in (("read", {"path": str(Path(__file__))}), ("raw_socket", {})):
            res, _ = await pool.run("_probe", {"what": what, **extra}, cpu_s=2, wall_s=20, queue_s=5)
            # EMFILE (RLIMIT_NOFILE) or, on Linux, EPERM from the seccomp filter first (ADR-0025)
            assert res["text"] in ("denied:OSError", "denied:PermissionError"), (what, res["text"])
        assert pool.stats["started"] == 1  # the probes were refused, not crashes
    finally:
        await pool.aclose()


def test_reg027_extraction_config_is_per_bound_and_read_once() -> None:
    small, large = _trafilatura_config(1000), _trafilatura_config(90_000)
    assert small.get("DEFAULT", "MAX_TREE_SIZE") == "1000"
    assert large.get("DEFAULT", "MAX_TREE_SIZE") == "90000"  # the first bound is not sticky
    assert _trafilatura_config(1000) is small
