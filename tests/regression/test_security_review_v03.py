"""Regressions from the v0.3 security review (docs/architecture/SECURITY_REVIEW_V03.md).

REG-022: canonical-archive packets of a scope without new writes, or left by a previous process,
outlived ``max_age_s`` (they were only pruned when the same scope wrote again).
REG-023: the audit log used a plain FileHandler, which keeps writing to a file that logrotate has
renamed, so audit retention could not be enforced without restarting the server.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest

from dre.evidence.archive import SWEEP_INTERVAL_S, CanonicalArchive
from dre.transports import access
from tests.conftest import RELEASE_REQ


@pytest.mark.anyio
async def test_reg022_archive_expires_every_scope(engine: Any, tmp_path: Path) -> None:
    p = await engine.research(RELEASE_REQ)
    root = tmp_path / "arch"
    a = CanonicalArchive(root, max_packets_per_scope=10, max_age_s=3600)
    idle = a.store("idle-client", p)
    stale_tmp = idle.parent / ".tmp-interrupted.json"
    stale_tmp.write_text("{}")
    old = time.time() - 7200
    os.utime(idle, (old, old))
    os.utime(stale_tmp, (old, old))
    unrelated = root / "not-an-archive-dir"
    unrelated.mkdir()
    (unrelated / "keep.json").write_text("{}")

    # a restarted server: construction sweeps every scope
    CanonicalArchive(root, max_packets_per_scope=10, max_age_s=3600)
    assert not idle.exists() and not stale_tmp.exists()
    assert (unrelated / "keep.json").exists()  # only directories the archive creates are touched

    # a running server: writes in one scope also expire another scope's packets (rate-limited)
    idle2 = a.store("idle-client", p)
    os.utime(idle2, (old, old))
    a._last_sweep = time.monotonic() - SWEEP_INTERVAL_S  # the sweep interval has passed
    a.store("busy-client", p.model_copy(update={"request_id": "ab" * 16}))
    assert not idle2.exists()


@pytest.mark.skipif(os.name != "posix", reason="WatchedFileHandler is POSIX-only")
def test_reg023_audit_log_follows_rotation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "audit.jsonl"
    monkeypatch.setenv("DRE_AUDIT_LOG", str(log))
    saved = list(access._audit.handlers)
    for h in saved:
        access._audit.removeHandler(h)
    try:
        access.configure_audit()
        access.audit("research", client="c1", transport="rest", status="COMPLETE")
        log.rename(tmp_path / "audit.jsonl.1")  # what logrotate does
        access.audit("research", client="c2", transport="rest", status="COMPLETE")
        assert log.exists(), "audit records went to the rotated file"
        assert json.loads(log.read_text().strip())["client"] == "c2"
        assert json.loads((tmp_path / "audit.jsonl.1").read_text().strip())["client"] == "c1"
    finally:
        for h in list(access._audit.handlers):
            access._audit.removeHandler(h)
            h.close()
        for h in saved:
            access._audit.addHandler(h)
        access._audit.setLevel(logging.INFO)


def test_token_command_prints_random_token_and_its_hash() -> None:
    out = []
    for _ in range(2):
        r = subprocess.run([sys.executable, "-m", "dre", "token"], capture_output=True, text=True, check=True)
        out.append(json.loads(r.stdout))
    for d in out:
        assert len(d["token"]) >= 43  # token_urlsafe(32): 256 bits
        assert d["token_sha256"] == hashlib.sha256(d["token"].encode()).hexdigest()
    assert out[0]["token"] != out[1]["token"]
