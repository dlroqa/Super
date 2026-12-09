"""realworld_v2 replay (closure §10): gzip-stored pages and fragment URLs resolve to the recorded
canonical page; a hash mismatch is an error, never served."""

from __future__ import annotations

import gzip
import hashlib
import importlib.util
from pathlib import Path

import anyio
import pytest

REPO = Path(__file__).resolve().parents[2]


def _mod():
    spec = importlib.util.spec_from_file_location(
        "snapshot_realworld", REPO / "benchmarks/snapshot_realworld.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_replay_reads_gzip_and_canonical_fallback(tmp_path: Path) -> None:
    m = _mod()
    body = b"<html><body><p>Phobos and Deimos</p></body></html>"
    sha = hashlib.sha256(body).hexdigest()
    (tmp_path / f"{sha}.gz").write_bytes(gzip.compress(body, mtime=0))
    url = "https://en.wikipedia.org/wiki/Moons_of_Mars"
    pages = {"_attempts": [], url: {"final_url": url, "status": 200, "content_type": "text/html",
                                     "binary": False, "sha256": sha}}  # fmt: skip
    f = m.ReplayFetcher(pages, tmp_path)
    r = anyio.run(lambda: f.fetch(url + "#Names"))
    assert "Deimos" in r.text and f.misses == []
    (tmp_path / f"{sha}.gz").write_bytes(gzip.compress(b"tampered", mtime=0))
    with pytest.raises(RuntimeError, match="hash mismatch"):
        anyio.run(lambda: f.fetch(url))
