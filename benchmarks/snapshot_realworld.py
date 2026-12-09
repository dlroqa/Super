"""Real search snapshots: record live, replay deterministically (corrective directive §9–§10).

``record``: runs DRE live (SearXNG restricted to English Wikipedia's search API, see
``benchmarks/snapshot/searxng-wikipedia.yml``) once per objective and mode, with recording
wrappers around the provider and the fetcher. It stores, per dataset:

- ``snapshot/searches.json``: every query DRE issued, with its ranked results (rank, URL, title,
  snippet, provider) and retrieval time. These are actual search results, not simulated search.
- ``snapshot/pages.json`` plus ``snapshot/pages/<sha256>``: every fetched response (final URL,
  status, content type, ETag/Last-Modified, retrieval time, byte length, SHA-256).

Packets from the recording run are not stored or inspected: labels are checked against page text
before any scoring.

``replay``: a provider and a fetcher over the snapshot. A query or URL not in the snapshot is a
**replay miss** (an empty result list, or a network failure), counted and reported, never
fetched live. Scoring follows ``eval_realworld.py``.

    python benchmarks/snapshot_realworld.py record --dataset benchmarks/datasets/realworld_v2 \\
        --searxng http://127.0.0.1:8889
    python benchmarks/snapshot_realworld.py labels --dataset benchmarks/datasets/realworld_v2
    python benchmarks/snapshot_realworld.py replay --dataset benchmarks/datasets/realworld_v2 \\
        --out benchmarks/reports/ci/realworld_v2
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import statistics
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from dre.cache.store import Cache  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.contracts.models import Freshness, SearchResult  # noqa: E402
from dre.orchestration.engine import ResearchEngine  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402
from dre.ranking.scoring import canonical_url  # noqa: E402
from dre.retrieval.http import FetchError, FetchResult  # noqa: E402

MODES = ("quick", "standard")
_TAG = re.compile(r"<[^>]+>")


def _objectives(ds: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in (ds / "objectives.jsonl").read_text().splitlines() if x.strip()]


def _settings(**kw: Any) -> Any:
    return load_settings(REPO / "config", defaults__isolation={"mode": "process"}, cache__enabled=False, **kw)


# ------------------------------------------------------------------------------------ record
async def record(ds: Path, searxng: str) -> dict[str, Any]:
    snap = ds / "snapshot"
    (snap / "pages").mkdir(parents=True, exist_ok=True)
    searches: dict[str, Any] = {}
    pages: dict[str, Any] = {}
    import os

    os.environ["DRE_SEARXNG_URL"] = searxng  # a trusted provider endpoint (REQ-SEC-003)
    s = _settings()
    for mode in MODES:
        eng = create_engine(
            s, backend="searxng", cache=Cache(sqlite_path=None, l1_max_entries=0, enabled=False)
        )
        prov, fet = eng.provider, eng.fetcher
        real_search, real_fetch = prov.search, fet.fetch

        async def search(query: str, _real: Any = real_search, **k: Any) -> list[SearchResult]:
            res = await _real(query, **k)
            searches.setdefault(
                query,
                {
                    "retrieved_at": datetime.now(UTC).isoformat(timespec="seconds"),
                    "provider": "searxng:mediawiki(en.wikipedia.org)",
                    "results": [
                        {"rank": r.rank, "url": r.url, "title": r.title, "snippet": r.snippet} for r in res
                    ],
                },
            )
            return res

        async def fetch(url: str, _real: Any = real_fetch, **k: Any) -> FetchResult:
            try:
                r = await _real(url, **k)
            except FetchError as exc:
                pages.setdefault(url, {"error": exc.kind, "status": getattr(exc, "status", None)})
                raise
            body = r.body or r.text.encode("utf-8")
            sha = hashlib.sha256(body).hexdigest()
            (snap / "pages" / sha).write_bytes(body)
            pages.setdefault(url, {
                "final_url": r.final_url, "status": r.status, "content_type": r.content_type,
                "binary": bool(r.body), "etag": r.etag, "last_modified": r.last_modified,
                "retrieved_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "bytes": len(body), "sha256": sha,
            })  # fmt: skip
            return r

        prov.search = search  # type: ignore[method-assign]
        fet.fetch = fetch  # type: ignore[method-assign]
        try:
            for o in _objectives(ds):
                await eng.research({**o["request"], "mode": mode})  # packet deliberately discarded
                await anyio.sleep(1.0)  # be gentle with the public API
        finally:
            await eng.aclose()
    (snap / "searches.json").write_text(json.dumps(searches, indent=1, ensure_ascii=False) + "\n")
    (snap / "pages.json").write_text(json.dumps(pages, indent=1, ensure_ascii=False) + "\n")
    return {"queries": len(searches), "pages": len(pages)}


# ------------------------------------------------------------------------------------ acquire
# Mandatory closure §9: owner-authorized contact reference, used only by this acquisition step
# (never by the product). Wikimedia User-Agent policy: client name/version plus contact (a URL is
# accepted); robot policy: crawl /wiki/Article URLs without query parameters, honour robots.txt
# (which disallows /api/ for all agents), honour 429 Retry-After, request gzip.
ACQUISITION_UA = "DRE-MCP/0.5-RC (https://github.com/dlroqa/Super) bot"
ACQUIRE_DELAY_S = 2.0  # serial requests, well below the 5 req/s unauthenticated guidance
MAX_RETRY_AFTER_S = 60.0


def acquire(ds: Path) -> dict[str, Any]:
    """Fetch every recorded result page once (canonical /wiki/ URL), serially; stop on HTTP 403."""
    import gzip

    import httpx

    snap = ds / "snapshot"
    (snap / "pages").mkdir(parents=True, exist_ok=True)
    searches = json.loads((snap / "searches.json").read_text())
    old = json.loads((snap / "pages.json").read_text())
    history = old.get("_attempts", [])
    if "outcome" in old:  # the 2026-12-08 refused attempt, preserved
        history.append({k: old[k] for k in ("outcome", "reason", "attempted_at", "attempts") if k in old})
    urls = sorted({canonical_url(r["url"]) for q in searches.values() for r in q["results"]})
    pages: dict[str, Any] = {k: v for k, v in old.items() if k.startswith("https://")}
    stop = None
    headers = {"User-Agent": ACQUISITION_UA, "Accept-Encoding": "gzip", "Accept": "text/html"}
    with httpx.Client(headers=headers, timeout=30.0, follow_redirects=False) as client:
        for url in urls:
            if "sha256" in pages.get(url, {}):
                continue
            if not url.startswith("https://en.wikipedia.org/wiki/") or "?" in url:
                pages[url] = {"error": "not_acquired", "reason": "outside /wiki/ article URLs"}
                continue
            for _attempt in range(3):
                r = client.get(url)
                if r.status_code == 429:
                    wait = float(r.headers.get("retry-after") or 5)
                    if wait > MAX_RETRY_AFTER_S:
                        stop = f"429 with Retry-After {wait}s at {url}"
                        break
                    time.sleep(wait)
                    continue
                break
            if stop:
                break
            now = datetime.now(UTC).isoformat(timespec="seconds")
            if r.status_code == 403:
                stop = f"HTTP 403 at {url}: {r.text[:160]!r}"
                pages[url] = {"error": "blocked", "status": 403, "retrieved_at": now}
                break
            if r.status_code in (301, 302, 303, 307, 308):  # redirect: recorded, not followed
                pages[url] = {
                    "error": "redirect",
                    "status": r.status_code,
                    "location": r.headers.get("location"),
                    "retrieved_at": now,
                }
            elif r.status_code != 200:
                pages[url] = {"error": "http", "status": r.status_code, "retrieved_at": now}
            else:
                body = r.content
                sha = hashlib.sha256(body).hexdigest()
                (snap / "pages" / f"{sha}.gz").write_bytes(gzip.compress(body, mtime=0))
                hd = r.headers
                pages[url] = {
                    "final_url": url, "status": 200, "content_type": hd.get("content-type", "text/html"),
                    "binary": False, "etag": hd.get("etag"), "last_modified": hd.get("last-modified"),
                    "retrieved_at": now, "bytes": len(body), "sha256": sha,
                    "acquired_with": {"user_agent": ACQUISITION_UA, "method": "GET /wiki/ article URL"},
                }  # fmt: skip
            time.sleep(ACQUIRE_DELAY_S)
    out = {"_attempts": history, **dict(sorted(pages.items()))}
    if stop:
        out["_attempts"].append({"outcome": "STOPPED", "reason": stop,
                                 "attempted_at": datetime.now(UTC).date().isoformat()})  # fmt: skip
    (snap / "pages.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    got = sum("sha256" in v for k, v in pages.items())
    return {"urls": len(urls), "acquired": got, "failed": len(urls) - got, "stopped": stop}


# ------------------------------------------------------------------------------------ replay
class ReplayProvider:
    name = "replay"
    cost_per_request_usd = 0.0

    def __init__(self, searches: dict[str, Any]) -> None:
        self.searches = searches
        self.misses: list[str] = []

    async def search(self, query: str, *, freshness: Freshness, language: str | None, region: str | None,
                     limit: int, timeout_s: float) -> list[SearchResult]:  # fmt: skip
        rec = self.searches.get(query)
        if rec is None:
            self.misses.append(query)
            return []
        at = datetime.fromisoformat(rec["retrieved_at"])
        return [
            SearchResult(
                url=r["url"],
                title=r["title"],
                snippet=r["snippet"],
                provider="replay",
                rank=r["rank"],
                retrieved_at=at,
                query=query,
            )
            for r in rec["results"][:limit]
        ]

    async def aclose(self) -> None:
        return None


class ReplayFetcher:
    def __init__(self, pages: dict[str, Any], root: Path) -> None:
        self.pages, self.root = pages, root
        self.misses: list[str] = []

    async def fetch(self, url: str, **_: Any) -> FetchResult:
        rec = self.pages.get(url) or self.pages.get(canonical_url(url))
        if rec is None:
            self.misses.append(url)
            raise FetchError("network")
        if "error" in rec:
            raise FetchError(rec["error"], status=rec.get("status"))
        body = _read_page(self.root, rec["sha256"])
        if hashlib.sha256(body).hexdigest() != rec["sha256"]:
            raise RuntimeError(f"snapshot page hash mismatch: {url}")
        return FetchResult(
            requested_url=url, final_url=rec["final_url"], status=rec["status"],
            content_type=rec["content_type"], text="" if rec["binary"] else body.decode("utf-8", "replace"),
            wire_bytes=len(body), etag=rec.get("etag"), last_modified=rec.get("last_modified"),
            body=body if rec["binary"] else b"", head=body[:1024],
        )  # fmt: skip

    async def aclose(self) -> None:
        return None


def _read_page(root: Path, sha: str) -> bytes:
    gz = root / f"{sha}.gz"
    if gz.is_file():
        import gzip

        return gzip.decompress(gz.read_bytes())
    return (root / sha).read_bytes()


def _page_texts(ds: Path) -> dict[str, str]:
    snap = ds / "snapshot"
    pages = json.loads((snap / "pages.json").read_text())
    out = {}
    for url, rec in pages.items():
        if isinstance(rec, dict) and "sha256" in rec and not rec["binary"]:
            raw = _read_page(snap / "pages", rec["sha256"]).decode("utf-8", "replace")
            out[url] = re.sub(r"\s+", " ", _TAG.sub(" ", raw))
    return out


def labels(ds: Path) -> list[str]:
    """Expected values that occur in no recorded page (checked before any scoring)."""
    texts = " ".join(_page_texts(ds).values()).casefold()
    return [f"{o['id']}: {v!r}" for o in _objectives(ds) for v in o["expected"] if v.casefold() not in texts]


async def replay(ds: Path) -> tuple[list[dict[str, Any]], dict[str, int]]:
    snap = ds / "snapshot"
    searches = json.loads((snap / "searches.json").read_text())
    pages = json.loads((snap / "pages.json").read_text())
    rows: list[dict[str, Any]] = []
    miss: Counter[str] = Counter()
    for mode in MODES:
        prov, fet = ReplayProvider(searches), ReplayFetcher(pages, snap / "pages")
        eng = ResearchEngine(
            _settings(), prov, fet, cache=Cache(sqlite_path=None, l1_max_entries=0, enabled=False)
        )
        try:
            for o in _objectives(ds):
                diag: dict[str, Any] = {}
                cands: list[str] = []
                t0 = time.perf_counter()
                p = await eng.research({**o["request"], "mode": mode}, diagnostics=diag, candidates_out=cands)
                ms = (time.perf_counter() - t0) * 1000
                text = " ".join(e.passage for e in p.evidence).casefold()
                exp = [v.casefold() for v in o["expected"]]
                recall = (sum(v in text for v in exp) / len(exp)) if exp else None
                primary = {canonical_url(u).split("#", 1)[0] for u in o.get("primary", [])}
                pkt = {canonical_url(s.url).split("#", 1)[0] for s in p.sources}
                cand = {canonical_url(u).split("#", 1)[0] for u in cands}
                un = bool(o.get("expect_insufficient"))
                ids = {s.id for s in p.sources}
                rows.append({
                    "id": o["id"], "mode": mode, "status": p.status.value, "fact_recall": recall,
                    "incorrect_complete": p.status.value == "COMPLETE"
                    and (un or (recall is not None and recall < 1)),
                    "appropriate_abstention": (p.status.value != "COMPLETE") if un else None,
                    "primary_in_candidates": bool(primary & cand) if primary else None,
                    "primary_in_packet": bool(primary & pkt) if primary else None,
                    "citations_resolve": all(e.source_id in ids for e in p.evidence),
                    "packet_bytes": len(p.model_dump_json().encode()), "backend_ms": round(ms, 1),
                    "cpu_ms": diag.get("cpu_ms_request"),
                })  # fmt: skip
        finally:
            await eng.aclose()
        miss[f"{mode}:search_miss"] += len(prov.misses)
        miss[f"{mode}:fetch_miss"] += len(fet.misses)
    return rows, dict(miss)


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out = {}
    for mode in MODES:
        v = [r for r in rows if r["mode"] == mode]
        ans = [r["fact_recall"] for r in v if r["fact_recall"] is not None]
        una = [r for r in v if r["appropriate_abstention"] is not None]
        prim = [r for r in v if r["primary_in_packet"] is not None]
        out[mode] = {
            "n": len(v),
            "fact_recall": round(statistics.mean(ans), 3) if ans else None,
            "complete": sum(r["status"] == "COMPLETE" for r in v),
            "incorrect_complete": sum(r["incorrect_complete"] for r in v),
            "appropriate_abstention": f"{sum(r['appropriate_abstention'] for r in una)}/{len(una)}",
            "primary_in_candidates": round(statistics.mean(bool(r["primary_in_candidates"]) for r in prim), 3)
            if prim else None,
            "primary_in_packet": round(statistics.mean(bool(r["primary_in_packet"]) for r in prim), 3)
            if prim else None,
            "citations_resolve": all(r["citations_resolve"] for r in v),
            "packet_bytes_p50": statistics.median(r["packet_bytes"] for r in v),
            "backend_ms_p50": statistics.median(r["backend_ms"] for r in v),
            "cpu_ms_p50": statistics.median(r["cpu_ms"] or 0 for r in v),
        }  # fmt: skip
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["record", "acquire", "labels", "replay"])
    ap.add_argument("--dataset", type=Path, required=True)
    ap.add_argument("--searxng", default="http://127.0.0.1:8889")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.command == "record":
        print(json.dumps(anyio.run(record, a.dataset, a.searxng)))
        return 0
    if a.command == "acquire":
        print(json.dumps(acquire(a.dataset), indent=1))
        return 0
    if a.command == "labels":
        bad = labels(a.dataset)
        print(json.dumps({"label_problems": bad}, indent=1, ensure_ascii=False))
        return 1 if bad else 0
    bad = labels(a.dataset)
    rows, misses = anyio.run(replay, a.dataset)
    rep = {
        "benchmark": a.dataset.name,
        "kind": "replay of recorded live search results and pages (Wikipedia via SearXNG)",
        "platform": f"{platform.system()} {platform.machine()} py{platform.python_version()}",
        "outcome": "MEASURED" if not bad else "INVALID_LABELS",
        "label_problems": bad,
        "replay_misses": misses,
        "summary": summarize(rows),
        "cases": rows,
    }
    text = json.dumps(
        {k: rep[k] for k in ("outcome", "label_problems", "replay_misses", "summary")}, indent=1
    )
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
    print(text)
    return 0 if rep["outcome"] == "MEASURED" else 1


if __name__ == "__main__":
    sys.exit(main())
