"""Bounded, verifiable audit retention (REQ-SEC-012, V05 §26).

With ``DRE_AUDIT_MAX_BYTES``, DRE rotates the audit file itself and keeps at most
``DRE_AUDIT_BACKUPS`` old files, so disk use is bounded. Each new file starts with an
``audit_segment`` record linked to the previous chain value. A retained set whose oldest files
expired therefore still verifies, and the verifier says where it starts. A removed middle file,
an edit, or a cut head of the first retained file is still detected.
"""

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
from tests.conftest import REPO

KEY = "r" * 32
MAX = access.MIN_AUDIT_BYTES  # 64 KiB


def _setup(monkeypatch: pytest.MonkeyPatch, log: Path, *, chain: bool, backups: int = 3) -> None:
    monkeypatch.setenv("DRE_AUDIT_LOG", str(log))
    monkeypatch.setenv("DRE_AUDIT_MAX_BYTES", str(MAX))
    monkeypatch.setenv("DRE_AUDIT_BACKUPS", str(backups))
    if chain:
        monkeypatch.setenv("DRE_AUDIT_CHAIN", "1")
        monkeypatch.setenv("DRE_AUDIT_KEY", KEY)
    else:
        monkeypatch.delenv("DRE_AUDIT_CHAIN", raising=False)


@pytest.fixture
def isolated_audit(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    saved = list(access._audit.handlers)
    for h in saved:
        access._audit.removeHandler(h)
    monkeypatch.setattr(access, "_CHAIN", access._ChainState())
    monkeypatch.setattr(access, "_RETENTION", None)
    try:
        yield
    finally:
        for h in list(access._audit.handlers):
            access._audit.removeHandler(h)
            h.close()
        for h in saved:
            access._audit.addHandler(h)
        access._audit.setLevel(logging.INFO)


def _write(n: int) -> None:
    for i in range(n):
        access.audit("research", client=f"client-{i % 7}", transport="rest", status="COMPLETE", duration_ms=i)


def _files(log: Path) -> list[Path]:
    """Retained files, oldest first: audit.jsonl.N ... audit.jsonl.1, audit.jsonl."""
    rotated = sorted(log.parent.glob(log.name + ".*"), key=lambda p: -int(p.suffix[1:]))
    return [*rotated, log]


def _lines(files: list[Path]) -> list[str]:
    return [ln for f in files for ln in f.read_text().splitlines()]


def test_disk_use_is_bounded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated_audit: None) -> None:
    log = tmp_path / "audit.jsonl"
    _setup(monkeypatch, log, chain=False, backups=3)
    access.configure_audit()
    _write(6000)  # ~1 MB of records into 4 x 64 KiB files
    files = _files(log)
    assert len(files) == 4  # backups + current
    assert all(f.stat().st_size <= MAX + 512 for f in files)
    assert sum(f.stat().st_size for f in files) <= 4 * (MAX + 512)
    first = json.loads(files[0].read_text().splitlines()[0])
    assert first["event"] == "audit_segment" and first["segment"] > 3  # older segments expired


def test_chain_verifies_after_old_files_expire(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated_audit: None
) -> None:
    log = tmp_path / "audit.jsonl"
    _setup(monkeypatch, log, chain=True, backups=2)
    access.configure_audit()
    _write(4000)
    files = _files(log)
    assert len(files) == 3
    r = access.verify_audit_chain(_lines(files), KEY)
    assert r["ok"], r
    assert r["retained_from_seq"] > 0 and r["records"] == len(_lines(files))
    # every retained file starts at a segment boundary
    assert all(json.loads(f.read_text().splitlines()[0])["event"] == "audit_segment" for f in files)


@pytest.mark.parametrize("attack", ["drop_middle_file", "cut_head", "edit", "reorder_files"])
def test_tampering_with_a_retained_set_is_detected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated_audit: None, attack: str
) -> None:
    log = tmp_path / "audit.jsonl"
    _setup(monkeypatch, log, chain=True, backups=3)
    access.configure_audit()
    _write(5000)
    files = _files(log)
    assert len(files) == 4
    if attack == "drop_middle_file":
        lines = _lines([files[0], files[2], files[3]])
    elif attack == "cut_head":
        lines = _lines(files)[5:]
    elif attack == "edit":
        lines = _lines(files)
        rec = json.loads(lines[100])
        rec["status"] = "FAILED"
        lines[100] = json.dumps(rec)
    else:
        lines = _lines([files[1], files[0], files[2], files[3]])
    r = access.verify_audit_chain(lines, KEY)
    assert not r["ok"], (attack, r)


def test_without_retention_behaviour_is_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated_audit: None
) -> None:
    log = tmp_path / "audit.jsonl"
    monkeypatch.setenv("DRE_AUDIT_LOG", str(log))
    monkeypatch.delenv("DRE_AUDIT_MAX_BYTES", raising=False)
    monkeypatch.delenv("DRE_AUDIT_CHAIN", raising=False)
    access.configure_audit()
    _write(3000)
    assert access._RETENTION is None and not list(tmp_path.glob("audit.jsonl.*"))
    assert "audit_segment" not in log.read_text()


@pytest.mark.parametrize(
    ("max_bytes", "backups"),
    [("1000", "3"), ("abc", "3"), (str(MAX), "0"), (str(MAX), "1001"), (str(MAX), "x")],
)
def test_invalid_retention_settings_are_refused(
    monkeypatch: pytest.MonkeyPatch, isolated_audit: None, max_bytes: str, backups: str
) -> None:
    monkeypatch.setenv("DRE_AUDIT_MAX_BYTES", max_bytes)
    monkeypatch.setenv("DRE_AUDIT_BACKUPS", backups)
    with pytest.raises(ValueError, match="DRE_AUDIT"):
        access.configure_audit()


def test_cli_audit_verify_reports_retention(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated_audit: None
) -> None:
    log = tmp_path / "audit.jsonl"
    _setup(monkeypatch, log, chain=True, backups=2)
    access.configure_audit()
    _write(4000)
    for h in list(access._audit.handlers):
        h.flush()
    env = {**os.environ, "DRE_AUDIT_KEY": KEY, "PYTHONPATH": str(REPO / "src")}
    out = subprocess.run(
        [sys.executable, "-m", "dre.cli.main", "audit-verify", *map(str, _files(log))],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert out.returncode == 0, out.stderr
    rep = json.loads(out.stdout)
    assert rep["ok"] and rep["retained_from_seq"] > 0
