"""Opt-in tamper-evident audit chain (DRE_AUDIT_CHAIN, SECURITY_REVIEW_V04 finding 3)."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from dre.transports import access

KEY = "k" * 32


@pytest.fixture
def chained(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    log = tmp_path / "audit.jsonl"
    monkeypatch.setenv("DRE_AUDIT_LOG", str(log))
    monkeypatch.setenv("DRE_AUDIT_CHAIN", "1")
    monkeypatch.setenv("DRE_AUDIT_KEY", KEY)
    saved = list(access._audit.handlers)
    for h in saved:
        access._audit.removeHandler(h)
    monkeypatch.setattr(access, "_CHAIN", access._ChainState())
    try:
        access.configure_audit()
        yield log
    finally:
        for h in list(access._audit.handlers):
            access._audit.removeHandler(h)
            h.close()
        for h in saved:
            access._audit.addHandler(h)
        access._audit.setLevel(logging.INFO)


def _write(n: int) -> None:
    for i in range(n):
        access.audit("research", client=f"c{i}", transport="rest", status="COMPLETE", duration_ms=i)


def test_intact_chain_verifies_and_restarts_start_new_chains(chained: Path) -> None:
    _write(5)
    lines = chained.read_text().splitlines()
    assert json.loads(lines[0])["event"] == "audit_chain_start" and len(lines) == 6
    assert all({"seq", "chain"} <= set(json.loads(x)) for x in lines)
    r = access.verify_audit_chain(lines, KEY)
    assert r["ok"] and r["records"] == 6 and r["chains"] == 1
    access._CHAIN.key, access._CHAIN.seq = None, 0  # a restart: the next configure starts a new chain
    access.configure_audit()
    _write(2)
    r = access.verify_audit_chain(chained.read_text().splitlines(), KEY)
    assert r["ok"] and r["chains"] == 2


@pytest.mark.parametrize("attack", ["modify", "delete", "reorder", "insert_unchained", "wrong_key"])
def test_tampering_is_detected(chained: Path, attack: str) -> None:
    _write(5)
    lines = chained.read_text().splitlines()
    key = KEY
    if attack == "modify":
        rec = json.loads(lines[3])
        rec["status"] = "FAILED"
        lines[3] = json.dumps(rec)
    elif attack == "delete":
        del lines[2]
    elif attack == "reorder":
        lines[2], lines[3] = lines[3], lines[2]
    elif attack == "insert_unchained":
        lines.insert(2, json.dumps({"event": "research", "client": "x", "transport": "rest"}))
    else:
        key = "z" * 32
    r = access.verify_audit_chain(lines, key)
    assert not r["ok"] and r["line"] <= 4, r


def test_chain_requires_a_configured_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DRE_AUDIT_CHAIN", "1")
    monkeypatch.delenv("DRE_AUDIT_KEY", raising=False)
    monkeypatch.setattr(access, "_CHAIN", access._ChainState())
    with pytest.raises(ValueError, match="DRE_AUDIT_KEY"):
        access._configure_chain()


def test_default_records_are_unchanged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DRE_AUDIT_CHAIN", raising=False)
    monkeypatch.setattr(access, "_CHAIN", access._ChainState())
    access._configure_chain()
    assert access._CHAIN.key is None


@pytest.mark.skipif(os.name != "posix", reason="WatchedFileHandler (rotation) is POSIX-only")
def test_audit_verify_command_across_rotated_files(chained: Path) -> None:
    _write(3)
    rotated = chained.with_name("audit.jsonl.1")
    chained.rename(rotated)  # what logrotate does; the watched handler reopens the file
    _write(2)
    env = {**os.environ, "DRE_AUDIT_KEY": KEY, "PYTHONPATH": str(Path(access.__file__).parents[2])}
    ok = subprocess.run(
        [sys.executable, "-m", "dre", "audit-verify", str(rotated), str(chained)],
        env=env,
        capture_output=True,
        text=True,
    )
    assert ok.returncode == 0 and json.loads(ok.stdout)["records"] == 6, ok.stderr
    bad = subprocess.run(
        [sys.executable, "-m", "dre", "audit-verify", str(chained), str(rotated)],
        env=env,
        capture_output=True,
        text=True,
    )
    assert bad.returncode == 1 and not json.loads(bad.stdout)["ok"]
