"""Live provider verification. Runs only in the `live-integration` workflow (manual dispatch or
the `run-live` PR label), against a private SearXNG container on the runner.

Every test is bounded (quick/standard profiles, explicit deadlines) and writes the actual
measurements it observed to ``$DRE_LIVE_REPORT_DIR`` so the workflow artifact records
real numbers, not fixture results.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import anyio
import pytest

from dre.cache.store import Cache
from dre.compression.extractive import estimate_tokens
from dre.config.settings import load_settings
from dre.contracts.models import EvidencePacket, ResearchStatus
from dre.orchestration.factory import create_engine
from tests.conftest import REPO

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("DRE_SEARXNG_URL"), reason="DRE_SEARXNG_URL not set"),
]
REPORT_DIR = Path(os.environ.get("DRE_LIVE_REPORT_DIR", "reports/live"))
OBJECTIVES = [
    "What is the Model Context Protocol and who created it?",
    "What is the latest stable release of the Python programming language?",
    "What does HTTP status code 429 mean?",
]


def record(name: str, data: dict[str, Any]) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / f"{name}.json").write_text(json.dumps(data, indent=2, default=str))


def summary(p: EvidencePacket) -> dict[str, Any]:
    return {
        "status": p.status.value,
        "metrics": p.metrics.model_dump(),
        "evidence_items": len(p.evidence),
        "fetched_items": sum(not e.snippet_only for e in p.evidence),
        "sources": [s.url for s in p.sources],
        "serialized_bytes": len(p.to_compact_json().encode("utf-8")),
        "limitations": p.limitations,
    }


@pytest.mark.anyio
async def test_live_searxng_connectivity_and_search_results() -> None:
    from dre.orchestration.factory import network_policy
    from dre.providers.searxng import SearxngProvider

    settings = load_settings(REPO / "config")
    sx = settings.providers.searxng
    prov = SearxngProvider(sx.base_url, policy=network_policy(settings))
    t0 = time.perf_counter()
    res = await prov.search(
        "python programming language", freshness="any", language=None, region=None, limit=10, timeout_s=8
    )
    ms = (time.perf_counter() - t0) * 1000
    await prov.aclose()
    record("connectivity", {"results": len(res), "latency_ms": round(ms, 1), "urls": [r.url for r in res]})
    assert len(res) >= 1
    assert all(r.url.startswith(("http://", "https://")) and r.provider == "searxng" for r in res)


@pytest.mark.anyio
async def test_live_research_returns_grounded_evidence() -> None:
    settings = load_settings(REPO / "config")
    out = []
    async with create_engine(settings, backend="searxng") as engine:
        for obj in OBJECTIVES:
            p = await engine.research({"objective": obj, "mode": "standard"})
            out.append({"objective": obj, **summary(p)})
            assert p.status in (ResearchStatus.COMPLETE, ResearchStatus.PARTIAL), p.limitations
            ids = {s.id for s in p.sources}
            assert p.evidence and all(e.source_id in ids for e in p.evidence)
            fetched = {e.source_id for e in p.evidence if not e.snippet_only}
            # provenance: every fetched passage's source carries the document hash
            assert all(s.content_hash for s in p.sources if s.id in fetched)
            assert all(s.url.startswith(("http://", "https://")) for s in p.sources)
    record("grounded_evidence", {"runs": out})
    assert sum(r["fetched_items"] > 0 for r in out) >= 2, "expected fetched page text for most objectives"


@pytest.mark.anyio
async def test_live_deadline_enforced() -> None:
    """Quick profile deadline is 5 s; the engine must return (any status) within it + slack."""
    settings = load_settings(REPO / "config")
    deadline = settings.budgets.profiles["quick"].deadline_s
    rows = []
    async with create_engine(settings, backend="searxng") as engine:
        for obj in OBJECTIVES:
            t0 = time.perf_counter()
            p = await engine.research({"objective": obj, "mode": "quick"})
            wall = time.perf_counter() - t0
            rows.append({"objective": obj, "wall_s": round(wall, 3), "status": p.status.value})
            assert wall <= deadline + 1.5, f"{wall:.2f}s exceeds {deadline}s deadline"
    record("deadline", {"deadline_s": deadline, "runs": rows})


@pytest.mark.anyio
async def test_live_cache_cold_warm_and_freshness(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    req = {"objective": OBJECTIVES[0], "mode": "quick"}
    cache = Cache(sqlite_path=tmp_path / "live.sqlite3")
    settings = load_settings(REPO / "config", cache__enabled=True)
    engine = create_engine(settings, backend="searxng", cache=cache)
    t0 = time.perf_counter()
    cold = await engine.research(req)
    cold_ms = (time.perf_counter() - t0) * 1000
    t1 = time.perf_counter()
    warm = await engine.research(req)
    warm_ms = (time.perf_counter() - t1) * 1000
    await engine.aclose()
    assert cold.metrics.pages_fetched >= 1
    assert warm.metrics.pages_fetched == 0 and warm.metrics.cache_hits >= 1

    # Same cache, but an administrator requires documents <= 1h old, and 2h have "passed"
    # for the engine's age check: cached results must not be served, the pages are
    # revalidated/refetched from the live web.
    strict = load_settings(
        REPO / "config",
        cache__enabled=True,
        cache__document_max_age_s={"day": 3600, "week": 3600, "month": 3600, "year": 3600, "any": 3600},
    )
    later = time.time() + 2 * 3600
    monkeypatch.setattr("dre.orchestration.engine.time.time", lambda: later)
    # engine.aclose() closed `cache`; reopen the same SQLite file (also checks persistence)
    cache2 = Cache(sqlite_path=tmp_path / "live.sqlite3")
    engine2 = create_engine(strict, backend="searxng", cache=cache2)
    aged = await engine2.research(req)
    await engine2.aclose()
    record(
        "cache",
        {
            "cold_ms": round(cold_ms, 1),
            "warm_ms": round(warm_ms, 1),
            "cold": summary(cold),
            "warm": summary(warm),
            "aged_beyond_max_age": summary(aged),
        },
    )
    assert aged.metrics.pages_fetched >= 1, "stale cached documents were served"


@pytest.mark.anyio
async def test_live_serialized_evidence_size_within_allowance() -> None:
    settings = load_settings(REPO / "config")
    rows = []
    async with create_engine(settings, backend="searxng") as engine:
        for allowance in (512, 1500, 4000):
            p = await engine.research(
                {"objective": OBJECTIVES[0], "mode": "standard", "max_evidence_tokens": allowance}
            )
            raw = p.to_compact_json()
            row = {
                "allowance": allowance,
                "serialized_bytes": len(raw.encode("utf-8")),
                "serialized_chars": len(raw),
                "estimated_tokens": estimate_tokens(raw),
                "reported_tokens": p.metrics.evidence_tokens,
                "evidence_items": len(p.evidence),
                "status": p.status.value,
            }
            try:
                import tiktoken

                for enc in ("o200k_base", "cl100k_base"):
                    row[f"tiktoken_{enc}"] = len(tiktoken.get_encoding(enc).encode(raw))
            except Exception as exc:  # optional; recorded, never faked
                row["tiktoken"] = f"unavailable: {type(exc).__name__}"
            rows.append(row)
            assert estimate_tokens(raw) <= allowance
            assert p.metrics.evidence_tokens <= allowance
    record("serialized_size", {"runs": rows})


@pytest.mark.anyio
async def test_live_private_destinations_still_blocked() -> None:
    from dre.orchestration.factory import fetch_limits, network_policy
    from dre.retrieval.http import FetchError, HttpFetcher

    settings = load_settings(REPO / "config")
    f = HttpFetcher(network_policy(settings), fetch_limits(settings))
    for url in (
        "http://169.254.169.254/latest/meta-data/",
        "http://127.0.0.1:8888/search?q=x",
        "http://localhost./",
        "http://[::ffff:127.0.0.1]:8888/",
    ):
        with pytest.raises(FetchError):
            await f.fetch(url, timeout_s=3)
    await f.aclose()


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.mark.anyio
async def test_live_mcp_streamable_http_call_and_cancellation() -> None:
    """Real MCP client -> dre-mcp (Streamable HTTP) -> live SearXNG and web; then a call that
    the client abandons must be cancelled on the server."""
    from mcp import Client

    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "-m", "dre.transports.mcp_server", "--backend", "searxng", "--no-cache",
         "--transport", "streamable-http", "--port", str(port)],
        cwd=REPO, env={**os.environ, "DRE_CACHE_ENABLED": "0"},
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )  # fmt: skip
    try:
        for _ in range(150):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                    break
            except OSError:
                time.sleep(0.2)
        async with Client(f"http://127.0.0.1:{port}/mcp") as c:
            assert [t.name for t in (await c.list_tools()).tools] == ["dre_web_research"]
            r = await c.call_tool("dre_web_research", {"objective": OBJECTIVES[2], "mode": "quick"})
            packet = EvidencePacket.model_validate(r.structured_content)
            assert packet.evidence
            t0 = time.monotonic()
            with anyio.move_on_after(0.8):  # abandon a deep (45 s budget) request early
                await c.call_tool("dre_web_research", {"objective": OBJECTIVES[0], "mode": "deep"})
            assert time.monotonic() - t0 < 5
    finally:
        await anyio.sleep(1.5)
        proc.terminate()
        _, err = proc.communicate(timeout=15)
    log = err.decode(errors="replace")
    record("mcp_http", {"first_call": summary(packet), "server_log_tail": log[-3000:]})
    assert "tool call cancelled by client" in log, log[-2000:]
    assert log.count("status=") == 1, "the abandoned deep request ran to completion"
