"""Static extraction and passage segmentation (MASTER "Extraction").

Trafilatura removes navigation, ads, scripts, styles, cookie banners and repeated
chrome; we keep headings, paragraphs and tables (with header rows). Input size is bounded
before parsing, and parsing runs in a worker thread so it cannot block the event loop.
Trafilatura is only ever given already-downloaded content; its own network fetching is
never used (all retrieval goes through the SSRF-guarded client).
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import logging
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, NoReturn

import anyio

from dre.evidence.documents import BINARY_FORMATS
from dre.ranking.scoring import canonical_url
from dre.security.content import strip_control_chars

if TYPE_CHECKING:
    from dre.isolation.pool import WorkerPool

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[\"'(\[]?[A-Z0-9])")
# a list item: "- x", "* x", "• x", "1. x", "2) x" (REG-040)
_LIST_ITEM = re.compile(r"^(?:[-*•]|\d{1,3}[.)])\s+\S")
_DIGIT = re.compile(r"\d")
# shortest list item kept below ``min_chars``: it must also carry a digit (a date, version,
# number), so navigation lists ("- Home") stay out
MIN_VALUE_ITEM_CHARS = 12
_WS = re.compile(r"[ \t ]+")


@dataclass
class Passage:
    text: str
    order: int
    hash: str = ""
    snippet_only: bool = False
    # where in a document the passage comes from (ADR-0022, ADR-0023), e.g. "page=3",
    # "slide=2", "sheet=Budget", "section=4"; becomes the source URL fragment. None for HTML
    locator: str | None = None

    def __post_init__(self) -> None:
        if not self.hash:
            self.hash = passage_hash(self.text)

    @property
    def page(self) -> int | None:
        """The PDF page number, when the locator is a page."""
        if self.locator and self.locator.startswith("page="):
            return int(self.locator[5:])
        return None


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
    # documents with parts (PDF pages, slides, sheets, sections; ADR-0022, ADR-0023):
    # (locator, start, end) of each part in ``text``
    spans: list[tuple[str, int, int]] | None = None
    parts_total: int | None = None
    parts_read: int | None = None
    truncated: bool = False  # part or character cap reached: only part of the document was read
    stopped_cpu: bool = False  # reading stopped at the soft per-document CPU deadline (REG-043)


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


_TRAFILATURA_BASE: Any = None
_TRAFILATURA_CONFIGS: dict[int, Any] = {}


def _trafilatura_config(max_tree_size: int) -> Any:
    """Trafilatura 2.x takes parser bounds from its config, not keyword arguments.

    Trafilatura's settings file is read once (``load_trafilatura_settings``); each tree-size
    bound gets its own in-memory copy, so no file is read while a document is extracted (an
    isolated worker cannot open files, ADR-0021) and every request's bound is honoured.
    """
    cfg = _TRAFILATURA_CONFIGS.get(max_tree_size)
    if cfg is None:
        import configparser

        cfg = configparser.ConfigParser()
        cfg.read_dict({"DEFAULT": dict(load_trafilatura_settings()["DEFAULT"])})
        cfg.set("DEFAULT", "MAX_TREE_SIZE", str(max_tree_size))
        cfg.set("DEFAULT", "EXTENSIVE_DATE_SEARCH", "off")
        cfg.set("DEFAULT", "SSRF_PROTECTION", "on")  # defensive; we never let it fetch anyway
        cfg.set("DEFAULT", "INSECURE_SSL_FALLBACK", "off")
        if len(_TRAFILATURA_CONFIGS) < 16:  # bounded: the bound comes from configuration
            _TRAFILATURA_CONFIGS[max_tree_size] = cfg
    return cfg


def load_trafilatura_settings() -> Any:
    """Read trafilatura's bundled settings file once (raw values, no interpolation)."""
    global _TRAFILATURA_BASE
    if _TRAFILATURA_BASE is None:
        from trafilatura.settings import use_config

        _TRAFILATURA_BASE = use_config()
    return _TRAFILATURA_BASE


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


RECORD_CONTINUATION = "  "  # marks a list item's continuation line in normalized text (REG-046)


def normalize_lines(text: str, *, records: bool = True) -> str:
    """Collapse whitespace inside each line and strip it: one line per extracted block.

    REG-046: the extractor renders a definition list ``<dt>term</dt><dd>value</dd>`` as the item
    ``- term`` followed by the value on an indented continuation line. Stripping made the value
    a line of its own. The segmenter then dropped the term as a short item without a digit and
    took the value for a heading of the next, unrelated paragraph, so a page's own value lost
    its label (calibration case e850-cont-058). A continuation line of a list item now keeps
    the marker :data:`RECORD_CONTINUATION`, so :func:`segment` keeps it with its item. Only
    whitespace changes; every word is kept verbatim and in order.

    ``records`` is False for ``text/plain`` documents. Their indentation is the author's layout,
    such as an RFC's table of contents, not the extractor's rendering of a definition list, so
    they are only stripped (realworld_v1 q11 and q12: an RFC contents list was joined into one
    record).
    """
    out: list[str] = []
    in_item = False
    for ln in text.splitlines():
        s = _WS.sub(" ", ln).strip()
        if (
            records
            and in_item
            and s
            and ln[:1] in (" ", "\t")
            and not _LIST_ITEM.match(s)
            and not s.startswith("|")
        ):
            out.append(RECORD_CONTINUATION + s)
            continue
        out.append(s)
        in_item = bool(_LIST_ITEM.match(s))
    return "\n".join(out)


def split_sentences(text: str) -> list[str]:
    return [s for s in _SENTENCE.split(text) if s.strip()]


def segment(text: str, *, min_chars: int, max_chars: int, records: bool = False) -> list[Passage]:
    """Split extracted text into verbatim passages.

    Table rows are grouped with their header; short heading lines are attached to the
    following paragraph; list items are passages of their own, kept when shorter than
    ``min_chars`` if they carry a digit (REG-040); over-long paragraphs are split at sentence
    boundaries. Every passage is composed of verbatim lines/sentences of ``text``.

    ``records`` (text from :func:`normalize_lines` only, REG-046): a list item followed by its
    marked continuation lines is one record, such as a definition term and its value. A record
    is kept from ``MIN_VALUE_ITEM_CHARS`` on, with or without a digit, because a term with its
    value is not a navigation entry.
    """
    raw = text.splitlines()
    lines = [ln.strip() for ln in raw]
    blocks: list[str] = []
    table: list[str] = []
    pending_heading: str | None = None
    items: set[int] = set()  # indexes of list-item blocks
    recs: set[int] = set()  # indexes of record blocks (an item with its continuation lines)

    def flush_table() -> None:
        nonlocal table
        if table:
            blocks.append("\n".join(table))
            table = []

    skip = 0
    for i, ln in enumerate(lines):
        if skip:
            skip -= 1
            continue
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
        if _LIST_ITEM.match(ln):
            # REG-040: a list item is a record, never a heading. Short items carry the values of
            # schedules, changelogs and definition lists ("- 3.13.0 final: Monday, 2024-10-07");
            # before, each was taken for a heading and dropped under ``min_chars``.
            if pending_heading is not None:
                blocks.append(pending_heading)
                pending_heading = None
            item = [ln]
            while (
                records
                and i + len(item) < len(raw)
                and raw[i + len(item)].startswith(RECORD_CONTINUATION)
                and lines[i + len(item)]
            ):
                item.append(lines[i + len(item)])
            skip = len(item) - 1
            blocks.append("\n".join(item))
            items.add(len(blocks) - 1)
            if len(item) > 1:
                recs.add(len(blocks) - 1)
            continue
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
    for bi, block in enumerate(blocks):
        if len(block) <= max_chars:
            if len(block) >= min_chars or (
                bi in items and len(block) >= MIN_VALUE_ITEM_CHARS and (bi in recs or _DIGIT.search(block))
            ):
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


def segment_spans(
    text: str, spans: list[tuple[str, int, int]], *, min_chars: int, max_chars: int
) -> list[Passage]:
    """Segment each part separately, so no passage spans two parts and each keeps its locator."""
    out: list[Passage] = []
    for loc, start, end in spans:
        for p in segment(text[start:end], min_chars=min_chars, max_chars=max_chars):
            out.append(Passage(p.text, len(out), locator=loc))
    return out


# kind=value; the value is a number or a percent-encoded name (sheet names), safe in a fragment
LOCATOR = re.compile(r"^(page|slide|section)=[1-9][0-9]{0,5}$|^sheet=[A-Za-z0-9%._~-]{1,200}$")


def _valid_spans(spans: object, text_len: int) -> list[tuple[str, int, int]]:
    if not isinstance(spans, list) or len(spans) > 5000:
        raise ValueError("spans")
    out: list[tuple[str, int, int]] = []
    last = -1
    for s in spans:
        if not (isinstance(s, list) and len(s) == 3 and isinstance(s[0], str)):
            raise ValueError("spans")
        loc, a, b = s
        if type(a) is not int or type(b) is not int or not LOCATOR.match(loc):
            raise ValueError("spans")
        if not last <= a <= b <= text_len:
            raise ValueError("spans")
        out.append((loc, a, b))
        last = b
    return out


def _validate_parts(resp: dict[str, Any]) -> dict[str, Any]:
    """Worker output is untrusted: check the document-part fields (ADR-0021 framing rules)."""
    text = resp["text"]
    count, read, trunc = resp.get("parts_total"), resp.get("parts_read"), resp.get("truncated")
    if type(count) is not int or type(read) is not int or not isinstance(trunc, bool):
        raise ValueError("part fields")
    if not 0 <= read <= count:
        raise ValueError("part fields")
    return {
        "spans": _valid_spans(resp.get("spans"), len(text)),
        "parts_total": count,
        "parts_read": read,
        "truncated": trunc,
        "stopped_cpu": resp.get("stopped_cpu") is True,
    }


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


_UNAVAILABLE = frozenset(
    {"queue_timeout", "restart_limit", "closed", "start_failed", "isolation_off", "memory_unavailable"}
)


class PdfLimits:
    """Per-document caps passed to the worker (``security.documents``; PDF and Office)."""

    def __init__(
        self,
        max_pages: int = 200,
        max_chars: int = 1_000_000,
        max_stream_bytes: int = 50_000_000,
        office: dict[str, int] | None = None,
    ) -> None:
        self.max_pages = max_pages
        self.max_chars = max_chars
        self.max_stream_bytes = max_stream_bytes
        self.office = office or {}

    def for_kind(self, kind: str) -> dict[str, int]:
        if kind == "pdf":
            return {
                "max_pages": self.max_pages,
                "max_chars": self.max_chars,
                "max_stream_bytes": self.max_stream_bytes,
            }
        return {"max_chars": self.max_chars, **self.office}


class ExtractionSkipped(RuntimeError):
    """The extraction was not started because ``should_start`` said no (spent CPU budget)."""


def _call_soon_threadsafe() -> Callable[..., Any]:
    """Non-blocking scheduler onto the current event loop, callable from any thread."""
    import asyncio

    try:
        return asyncio.get_running_loop().call_soon_threadsafe
    except RuntimeError:  # trio
        import trio  # type: ignore[import-not-found]

        return trio.lowlevel.current_trio_token().run_sync_soon  # type: ignore[no-any-return]


async def _run_in_slot(limiter: anyio.CapacityLimiter | None, func: Callable[..., Any], *args: Any) -> Any:
    """Run ``func`` in a worker thread that holds one ``limiter`` slot until it really ends.

    REG-035: ``anyio.to_thread.run_sync(..., abandon_on_cancel=True, limiter=...)`` releases the
    slot as soon as the waiting task is cancelled, while the abandoned thread keeps parsing. The
    thread cap (ADR-0017) then did not hold: every timed-out pathological page left a thread
    running outside the cap. Here the slot is taken on behalf of the thread and released by the
    thread itself when it finishes, or by the caller if the thread never started.
    """
    if limiter is None:
        return await anyio.to_thread.run_sync(func, *args, abandon_on_cancel=True)
    borrower = object()
    await limiter.acquire_on_behalf_of(borrower)
    lock = threading.Lock()
    state = {"started": False, "skip": False}
    soon = _call_soon_threadsafe()

    def work() -> Any:
        with lock:
            if state["skip"]:
                return None
            state["started"] = True
        try:
            return func(*args)
        finally:
            # never block here: the loop may have stopped (a blocking hand-off hung shutdown)
            with contextlib.suppress(Exception):  # the event loop is gone, and the limiter with it
                soon(limiter.release_on_behalf_of, borrower)

    try:
        return await anyio.to_thread.run_sync(work, abandon_on_cancel=True)
    except BaseException:
        with lock:
            if not state["started"]:
                state["skip"] = True
                limiter.release_on_behalf_of(borrower)
        raise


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
    body: bytes = b"",
    pdf: PdfLimits | None = None,
) -> ExtractedDocument | None:
    """Extract one document. ``cpu_ms`` (if given) receives the CPU time spent, measured per thread.

    With ``timeout_s`` the caller stops waiting after that long and gets :class:`ExtractionTimeout`;
    ``limiter`` caps concurrent extraction threads across requests (abandoned threads keep their
    slot until they finish, so they cannot pile up; REG-035). Loop-thread time is measured only between
    awaits, so other coroutines' work is never attributed to this document.
    """
    fmt = BINARY_FORMATS.get(content_type)
    if fmt is not None:
        lim = pdf or PdfLimits()
        return await _extract_parts(
            fmt,
            body,
            url=url,
            limits=lim.for_kind(fmt),
            min_passage_chars=min_passage_chars,
            max_passage_chars=max_passage_chars,
            timeout_s=timeout_s,
            cpu_ms=cpu_ms,
            should_start=should_start,
            pool=pool,
            cpu_allowance_s=cpu_allowance_s,
        )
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
                should_start=should_start,
            )
        except IsolationError as exc:
            if exc.kind == "not_started":
                raise ExtractionSkipped(url) from None
            _raise_isolation(exc, cpu_ms, t_w, wall)
        text, title, date, canonical = res["text"], res["title"], res["date"], res["canonical"]
        if cpu_ms is not None:
            cpu_ms.append(worker_ms)
        t0 = time.thread_time()
    else:
        try:
            with anyio.fail_after(timeout_s):
                (text, title, date, canonical), worker_ms = await _run_in_slot(
                    limiter, _timed_extract, raw, url, 50_000, should_start
                )
        except TimeoutError as exc:
            if cpu_ms is not None:
                cpu_ms.append((time.thread_time() - t0) * 1000)
            raise ExtractionTimeout(f"extraction exceeded {timeout_s} s") from exc
        if cpu_ms is not None:
            cpu_ms.append(worker_ms)
        t0 = time.thread_time()  # restart: the await may have run other coroutines on this thread
    text = normalize_lines(text, records=content_type != "text/plain")
    if not text.strip():
        if cpu_ms is not None:
            cpu_ms.append((time.thread_time() - t0) * 1000)
        return None
    content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    doc = ExtractedDocument(url, title.strip()[:512], text, _parse_meta_date(date), content_hash)
    if canonical is not None and canonical_url(canonical) != canonical_url(url):
        doc.declared_canonical = canonical_url(canonical)
    doc.passages = segment(text, min_chars=min_passage_chars, max_chars=max_passage_chars, records=True)
    if cpu_ms is not None:  # loop-thread work: normalization, hashing, segmentation
        cpu_ms.append((time.thread_time() - t0) * 1000)
    return doc


def _raise_isolation(exc: Exception, cpu_ms: list[float] | None, t_w: float, wall: float) -> NoReturn:
    kind = str(getattr(exc, "kind", "crash"))
    if cpu_ms is not None:  # conservative: a killed parse is charged its elapsed time
        cpu_ms.append((time.perf_counter() - t_w) * 1000 if kind not in _UNAVAILABLE else 0.0)
    if kind == "wall_timeout":
        raise ExtractionTimeout(f"isolated extraction exceeded {wall} s") from exc
    if kind in _UNAVAILABLE:
        raise ExtractionUnavailable(kind) from exc
    raise ExtractionFailed(kind) from exc


async def _extract_parts(
    kind: str,
    body: bytes,
    *,
    url: str,
    limits: dict[str, int],
    min_passage_chars: int,
    max_passage_chars: int,
    timeout_s: float | None,
    cpu_ms: list[float] | None,
    should_start: Callable[[], bool] | None,
    pool: WorkerPool | None,
    cpu_allowance_s: float,
) -> ExtractedDocument | None:
    """A PDF or Office document via an isolated worker (ADR-0022, ADR-0023). Never parsed in
    this process: without a worker pool the document is unavailable, not parsed in-process."""
    if pool is None:
        raise ExtractionUnavailable("isolation_off")
    from dre.isolation.pool import IsolationError

    if should_start is not None and not should_start():
        raise ExtractionSkipped(url)
    wall = timeout_s if timeout_s is not None else 30.0
    t_w = time.perf_counter()
    try:
        res, worker_ms = await pool.run(
            kind,
            {"data": base64.b64encode(body).decode("ascii"), **limits},
            cpu_s=cpu_allowance_s,
            wall_s=wall,
            queue_s=wall,
            validate=_validate_parts,
            should_start=should_start,
        )
    except IsolationError as exc:
        if exc.kind == "not_started":
            raise ExtractionSkipped(url) from None
        _raise_isolation(exc, cpu_ms, t_w, wall)
    if cpu_ms is not None:
        cpu_ms.append(worker_ms)
    t0 = time.thread_time()
    text: str = res["text"]
    if not text.strip():
        return None
    doc = ExtractedDocument(
        url,
        res["title"].strip()[:512],
        text,
        _parse_meta_date(res["date"]),
        hashlib.sha256(text.encode("utf-8")).hexdigest(),
    )
    doc.spans = res["spans"]
    doc.parts_total, doc.parts_read, doc.truncated = res["parts_total"], res["parts_read"], res["truncated"]
    doc.stopped_cpu = bool(res.get("stopped_cpu"))
    doc.passages = segment_spans(
        text, doc.spans or [], min_chars=min_passage_chars, max_chars=max_passage_chars
    )
    if cpu_ms is not None:
        cpu_ms.append((time.thread_time() - t0) * 1000)
    return doc
