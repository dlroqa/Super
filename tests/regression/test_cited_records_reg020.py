"""REG-020: documentation cited local pilot records that .gitignore kept out of the repository.

The v0.3 pilot report and README linked ``benchmarks/reports/host_pilot_v03`` while
``benchmarks/reports/*`` was ignored, so the cited evidence existed only on the author's machine.
Every ``benchmarks/reports/...`` path cited in Markdown must exist and must not be git-ignored.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
CITED = re.compile(r"benchmarks/reports/[A-Za-z0-9_./-]*[A-Za-z0-9_/-]")
DOCS = [REPO / "README.md", *sorted((REPO / "docs").rglob("*.md"))]


def _cited_record_dirs() -> set[str]:
    out: set[str] = set()
    for md in DOCS:
        for m in CITED.findall(md.read_text(encoding="utf-8")):
            parts = m.rstrip("/").split("/")
            if len(parts) >= 3:  # benchmarks/reports/<dir>
                out.add("/".join(parts[:3]))
    return out


def test_pilot_records_are_cited() -> None:
    assert {"benchmarks/reports/host_pilot", "benchmarks/reports/host_pilot_v03"} <= _cited_record_dirs()


@pytest.mark.skipif(
    shutil.which("git") is None or not (REPO / ".git").exists(), reason="needs a git checkout"
)
def test_cited_record_directories_are_tracked() -> None:
    for rel in sorted(_cited_record_dirs()):
        assert (REPO / rel).exists(), f"{rel} is cited in the docs but missing from the checkout"
        tracked = subprocess.run(
            ["git", "ls-files", "--", rel], cwd=REPO, capture_output=True, text=True, check=True
        ).stdout.split()
        assert tracked, f"{rel} is cited in the docs but not committed (check .gitignore)"
