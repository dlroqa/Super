"""Static extraction and passage segmentation (MASTER "Extraction").

Trafilatura removes navigation, ads, scripts, styles, cookie banners and repeated
chrome; we keep headings, paragraphs and tables (with header rows). Input size is bounded
before parsing, and parsing runs in a worker thread so it cannot block the event loop.
Trafilatura is only ever given already-downloaded content; its own network fetching is
never used (all retrieval goes through the SSRF-guarded client).
"""

from __future__ import annotations

import hashlib
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import anyio

from dre.ranking.scoring import canonical_url
from dre.security.content import strip_control_chars

if TYPE_CHECKING:
    from dre.isolation.pool import WorkerPool

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[\"'(\[]?[A-Z0-9])")
_WS = re.compile(r"[ \t ]+")


@dataclass
class Passage:
    text: str
    order: int
    hash: str = ""
    snippet_only: bool = False

    def __post_init__(self) -> None:
        if not self.hash:
            self.hash = passage_hash(self.text)


@dataclass
class ExtractedDocument:
    url: str
    title: str
    text: str
    published_at: datetime | None
    content_hash: str
    passages: list[Passage] = field(default_factory=list)
    # <link rel="canonical"> / og:url when it names a *different* URL than the one fetched:
    # the page declares another document as the original (syndication lineage signal).
    declared_canonical: str | None = None


def passage_hash(text: str) -> str:
    norm = " ".join(text.casefold().split())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def _parse_meta_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


_TRAFILATURA_CONFIG: Any = None


def _trafilatura_config(max_tree_size: int) -> Any:
    """Trafilatura 2.x takes parser bounds from its config, not keyword arguments."""
    global _TRAFILATURA_CONFIG
    if _TRAFILATURA_CONFIG is None:
        from trafilatura.settings import use_config

        cfg = use_config()
        cfg.set("DEFAULT", "MAX_TREE_SIZE", str(max_tree_size))
        cfg.set("DEFAULT", "EXTENSIVE_DATE_SEARCH", "off")
        cfg.set("DEFAULT", "SSRF_PROTECTION", "on")  # defensive; we never let it fetch anyway
        cfg.set("DEFAULT", "INSECURE_SSL_FALLBACK", "off")
        _TRAFILATURA_CONFIG = cfg
    return _TRAFILATURA_CONFIG


def _extract_sync(html: str, url: str, max_tree_size: int) -> tuple[str, str, str | None]:
    text, title, date, _ = _extract_sync_meta(html, url, max_tree_size)
    return text, title, date


def _extract_sync_meta(html: str, url: str, max_tree_size: int) -> tuple[str, str, str | None, str | None]:
    import trafilatura  # imported lazily: heavy import, only needed on extraction

    text = trafilatura.extract(
        html,
        url=url,
        output_format="txt",
        include_tables=True,
        include_comments=False,
        include_images=False,
        include_links=False,
        deduplicate=False,
        config=_trafilatura_config(max_tree_size),
    )
    title = ""
    date: str | None = None
    canonical: str | None = None
    try:
        meta = trafilatura.extract_metadata(html, default_url=url, extensive=False)
        if meta is not None:
            title = meta.title or ""
            date = meta.date
            declared = (meta.url or "").strip()
            if declared.startswith(("http://", "https://")) and len(declared) <= 2048:
                canonical = declared
    except Exception as exc:
        logging.getLogger("dre").debug("metadata extraction failed: %s", type(exc).__name__)
    return text or "", title, date, canonical


def split_sentences(text: str) -> list[str]:
    return [s for s in _SENTENCE.split(text) if s.strip()]


def segment(text: str, *, min_chars: int, max_chars: int) -> list[Passage]:
    """Split extracted text into verbatim passages.

    Table rows are grouped with their header; short heading lines are attached to the
    following paragraph; over-long paragraphs are split at sentence boundaries. Every
    passage is composed of verbatim lines/sentences of ``text``.
    """
    lines = [ln.strip() for ln in text.splitlines()]
    blocks: list[str] = []
    table: list[str] = []
    pending_heading: str | None = None

    def flush_table() -> None:
        nonlocal table
        if table:
            blocks.append("\n".join(table))
            table = []

    for ln in lines:
        if not ln:
            flush_table()
            continue
        if ln.startswith("|"):
            if pending_heading is not None and not table:
                table.append(pending_heading)
                pending_heading = None
            table.append(ln)
            continue
        flush_table()
        is_heading = (
            len(ln) < 80 and not ln.endswith((".", "!", "?", ":", ";", ",")) and len(ln.split()) <= 10
        )
        if is_heading:
            if pending_heading is not None:
                blocks.append(pending_heading)
            pending_heading = ln
            continue
        if pending_heading is not None:
            blocks.append(f"{pending_heading}\n{ln}")
            pending_heading = None
        else:
            blocks.append(ln)
    flush_table()
    if pending_heading is not None:
        blocks.append(pending_heading)

    passages: list[Passage] = []
    for block in blocks:
        if len(block) <= max_chars:
            if len(block) >= min_chars:
                passages.append(Passage(block, len(passages)))
            continue
        # split long paragraph at sentence boundaries (verbatim sentences)
        chunk = ""
        for sent in split_sentences(block):
            if chunk and len(chunk) + 1 + len(sent) > max_chars:
                if len(chunk) >= min_chars:
                    passages.append(Passage(chunk, len(passages)))
                chunk = sent
            else:
                chunk = f"{chunk} {sent}" if chunk else sent
        if chunk and len(chunk) >= min_chars and len(chunk) <= max_chars:
            passages.append(Passage(chunk, len(passages)))
    return passages


class ExtractionTimeout(TimeoutError):
    """The request stopped waiting for an extraction (ADR-0017). The worker thread cannot be
    killed; it finishes in the background, bounded by ``max_parse_chars``."""


class ExtractionFailed(RuntimeError):
    """Isolated extraction ended without a result that is a property of the page (ADR-0021):
    CPU or memory limit, crash, malformed or oversized output, parser error. Cached negatively."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


class ExtractionUnavailable(RuntimeError):
    """Isolated extraction could not run (queue wait, restart limit, shutdown). Not cached."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


_UNAVAILABLE = frozenset({"queue_timeout", "restart_limit", "closed", "start_failed"})


class ExtractionSkipped(RuntimeError):
    """The extraction was not started because ``should_start`` said no (spent CPU budget)."""


def _timed_extract(
    html: str, url: str, max_tree_size: int, should_start: Callable[[], bool] | None
) -> tuple[tuple[str, str, str | None, str | None], float]:
    # checked in the worker, i.e. after the limiter granted a slot: pages queued behind a slot
    # are skipped once the request's CPU budget is spent while they waited
    if should_start is not None and not should_start():
        raise ExtractionSkipped(url)
    t0 = time.thread_time()
    out = _extract_sync_meta(html, url, max_tree_size)
    return out, (time.thread_time() - t0) * 1000


async def extract_document(
    raw: str,
    *,
    url: str,
    content_type: str,
    max_parse_chars: int,
    min_passage_chars: int,
    max_passage_chars: int,
    timeout_s: float | None = None,
    limiter: anyio.CapacityLimiter | None = None,
    cpu_ms: list[float] | None = None,
    should_start: Callable[[], bool] | None = None,
    pool: WorkerPool | None = None,
    cpu_allowance_s: float = 2.0,
) -> ExtractedDocument | None:
    """Extract one document. ``cpu_ms`` (if given) receives the CPU time spent, measured per thread.

    With ``timeout_s`` the caller stops waiting after that long and gets :class:`ExtractionTimeout`;
    ``limiter`` caps concurrent extraction threads across requests (abandoned threads keep their
    slot until they finish, so they cannot pile up). Loop-thread time is measured only between
    awaits, so other coroutines' work is never attributed to this document.
    """
    t0 = time.thread_time()
    if len(raw) > max_parse_chars:
        raw = raw[:max_parse_chars]
    raw = strip_control_chars(raw)
    canonical: str | None = None
    date: str | None = None
    if content_type == "text/plain":
        text, title, date = raw, "", None
    elif pool is not None:
        # ADR-0021: parse in an isolated worker with a hard CPU allowance (POSIX) and a
        # wall-clock kill; the queue wait and the work share the extraction wait bound
        from dre.isolation.pool import IsolationError

        if should_start is not None and not should_start():
            raise ExtractionSkipped(url)
        wall = timeout_s if timeout_s is not None else 30.0
        t_w = time.perf_counter()
        try:
            res, worker_ms = await pool.run(
                "html",
                {"html": raw, "url": url, "max_tree_size": 50_000},
                cpu_s=cpu_allowance_s,
                wall_s=wall,
                queue_s=wall,
            )
        except IsolationError as exc:
            if cpu_ms is not None:  # conservative: a killed parse is charged its elapsed time
                cpu_ms.append((time.perf_counter() - t_w) * 1000 if exc.kind not in _UNAVAILABLE else 0.0)
            if exc.kind == "wall_timeout":
                raise ExtractionTimeout(f"isolated extraction exceeded {wall} s") from exc
            if exc.kind in _UNAVAILABLE:
                raise ExtractionUnavailable(exc.kind) from exc
            raise ExtractionFailed(exc.kind) from exc
        text, title, date, canonical = res["text"], res["title"], res["date"], res["canonical"]
        if cpu_ms is not None:
            cpu_ms.append(worker_ms)
        t0 = time.thread_time()
    else:
        try:
            with anyio.fail_after(timeout_s):
                (text, title, date, canonical), worker_ms = await anyio.to_thread.run_sync(
                    _timed_extract, raw, url, 50_000, should_start, abandon_on_cancel=True, limiter=limiter
                )
        except TimeoutError as exc:
            if cpu_ms is not None:
                cpu_ms.append((time.thread_time() - t0) * 1000)
            raise ExtractionTimeout(f"extraction exceeded {timeout_s} s") from exc
        if cpu_ms is not None:
            cpu_ms.append(worker_ms)
        t0 = time.thread_time()  # restart: the await may have run other coroutines on this thread
    text = "\n".join(_WS.sub(" ", ln).strip() for ln in text.splitlines())
    if not text.strip():
        if cpu_ms is not None:
            cpu_ms.append((time.thread_time() - t0) * 1000)
        return None
    content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    doc = ExtractedDocument(url, title.strip()[:512], text, _parse_meta_date(date), content_hash)
    if canonical is not None and canonical_url(canonical) != canonical_url(url):
        doc.declared_canonical = canonical_url(canonical)
    doc.passages = segment(text, min_chars=min_passage_chars, max_chars=max_passage_chars)
    if cpu_ms is not None:  # loop-thread work: normalization, hashing, segmentation
        cpu_ms.append((time.thread_time() - t0) * 1000)
    return doc
