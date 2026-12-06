"""In-process operational metrics with low-cardinality labels (REQ-TEL-001, ADR-0018).

No dependencies. Counters, up-down counters and histograms keyed by a small, fixed set of label
names whose values come from closed sets (status, profile, stage, outcome, ...). Request ids,
client ids, objectives, queries and URLs are **never** labels: unknown label names raise, and a
label value that does not look like a short identifier is replaced by ``"other"``. A URL or
free text therefore cannot become a metric series even by mistake.

Exporting is optional. :func:`dre.telemetry.otel.attach` forwards every record to the
OpenTelemetry API. Without an OpenTelemetry SDK configured by the operator that is a no-op.
"""

from __future__ import annotations

import functools
import logging
import re
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

# label names allowed on any metric; values are validated by _clean
ALLOWED_LABELS = frozenset(
    {"status", "profile", "stage", "outcome", "provider", "kind", "representation", "transport", "reason"}
)
_VALUE = re.compile(r"^[A-Za-z0-9_.-]{1,40}$")
# milliseconds; also used for token counts (the last buckets cover large packets)
DEFAULT_BUCKETS = (1, 5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 30000)

# instrument name -> (kind, unit, description); the closed catalogue of what DRE records
CATALOGUE: dict[str, tuple[str, str, str]] = {
    "dre.requests": ("counter", "1", "Research requests completed, by status and profile"),
    "dre.requests.in_flight": ("updown", "1", "Research requests currently running"),
    "dre.request.duration": ("histogram", "ms", "Wall time of a research request"),
    "dre.request.cpu": ("histogram", "ms", "Measured CPU time of a research request (ADR-0017)"),
    "dre.stage.duration": ("histogram", "ms", "Wall time spent in each pipeline stage"),
    "dre.search.duration": ("histogram", "ms", "Provider search time per query, including retries"),
    "dre.fetch.duration": ("histogram", "ms", "Page fetch time per attempt"),
    "dre.extraction.duration": ("histogram", "ms", "Document extraction wait time"),
    "dre.encoding.duration": ("histogram", "ms", "Serialization of the delivered representation"),
    "dre.cache.lookups": ("counter", "1", "Cache lookups by kind (search, document) and outcome"),
    "dre.provider.errors": ("counter", "1", "Failed provider searches, by provider and error kind"),
    "dre.budget.exhausted": ("counter", "1", "Requests that hit a budget limit, by limit"),
    "dre.evidence.tokens": ("histogram", "1", "Estimated tokens of the evidence packet"),
    "dre.dedup.removed": ("histogram", "1", "Passages removed as near-duplicates per request"),
    "dre.transport.denied": ("counter", "1", "Calls refused by a transport (auth, limits)"),
}

Labels = Mapping[str, str]
Sink = Callable[[str, str, float, dict[str, str]], None]


@functools.lru_cache(maxsize=1024)
def _value(v: str) -> str:
    # cached: legitimate values come from small closed sets; anything else maps to "other"
    return v if _VALUE.match(v) else "other"


def _clean(labels: Labels | None) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in (labels or {}).items():
        if k not in ALLOWED_LABELS:
            raise ValueError(f"label {k!r} is not an allowed low-cardinality label")
        out[k] = _value(str(v))
    return out


@dataclass
class _Hist:
    buckets: tuple[float, ...]
    counts: list[int]
    count: int = 0
    total: float = 0.0
    min: float = float("inf")
    max: float = float("-inf")

    def add(self, v: float) -> None:
        self.count += 1
        self.total += v
        self.min, self.max = min(self.min, v), max(self.max, v)
        for i, b in enumerate(self.buckets):
            if v <= b:
                self.counts[i] += 1
                return
        self.counts[-1] += 1  # overflow bucket

    def to_dict(self) -> dict[str, Any]:
        return {
            "count": self.count,
            "sum": round(self.total, 3),
            "min": round(self.min, 3) if self.count else None,
            "max": round(self.max, 3) if self.count else None,
            "buckets": dict(zip([*map(str, self.buckets), "+inf"], self.counts, strict=True)),
        }


@dataclass
class Metrics:
    """Thread-safe registry. ``enabled=False`` makes every call a cheap no-op."""

    enabled: bool = True
    buckets: tuple[float, ...] = DEFAULT_BUCKETS
    _sums: dict[tuple[str, tuple[tuple[str, str], ...]], float] = field(default_factory=dict)
    _hists: dict[tuple[str, tuple[tuple[str, str], ...]], _Hist] = field(default_factory=dict)
    _sinks: list[Sink] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def add_sink(self, sink: Sink) -> None:
        self._sinks.append(sink)

    def _emit(self, name: str, kind: str, value: float, labels: dict[str, str]) -> None:
        for sink in self._sinks:
            try:
                sink(name, kind, value, labels)
            except Exception as exc:  # telemetry must never break a request
                logging.getLogger("dre").debug("metrics sink failed: %s", type(exc).__name__)

    def add(self, name: str, value: float = 1, labels: Labels | None = None) -> None:
        """Counter (monotonic) or up-down counter, according to the catalogue."""
        if not self.enabled:
            return
        kind = CATALOGUE[name][0]
        if kind == "counter" and value < 0:
            raise ValueError(f"{name} is monotonic")
        lab = _clean(labels)
        key = (name, tuple(sorted(lab.items())))
        with self._lock:
            self._sums[key] = self._sums.get(key, 0.0) + value
        self._emit(name, kind, value, lab)

    def observe(self, name: str, value: float, labels: Labels | None = None) -> None:
        if not self.enabled:
            return
        if CATALOGUE[name][0] != "histogram":
            raise ValueError(f"{name} is not a histogram")
        lab = _clean(labels)
        key = (name, tuple(sorted(lab.items())))
        with self._lock:
            h = self._hists.get(key)
            if h is None:
                h = self._hists[key] = _Hist(self.buckets, [0] * (len(self.buckets) + 1))
            h.add(value)
        self._emit(name, "histogram", value, lab)

    def snapshot(self) -> dict[str, list[dict[str, Any]]]:
        """Current values: ``{name: [{"labels": {...}, "value": n} | {"labels": {...}, **hist}]}``."""
        out: dict[str, list[dict[str, Any]]] = {}
        with self._lock:
            for (name, lab), v in sorted(self._sums.items()):
                out.setdefault(name, []).append({"labels": dict(lab), "value": v})
            for (name, lab), h in sorted(self._hists.items(), key=lambda kv: kv[0]):
                out.setdefault(name, []).append({"labels": dict(lab), **h.to_dict()})
        return out

    def value(self, name: str, **labels: str) -> float:
        """Sum of a counter over every series whose labels include ``labels`` (tests, SDK)."""
        with self._lock:
            return sum(
                v for (n, lab), v in self._sums.items() if n == name and labels.items() <= dict(lab).items()
            )

    def count(self, name: str, **labels: str) -> int:
        """Number of histogram observations whose labels include ``labels``."""
        with self._lock:
            return sum(
                h.count
                for (n, lab), h in self._hists.items()
                if n == name and labels.items() <= dict(lab).items()
            )
