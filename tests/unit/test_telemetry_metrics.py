"""REQ-TEL-001 / ADR-0018: low-cardinality in-process metrics and the optional OTel bridge."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest

from dre.orchestration.engine import ResearchEngine
from dre.telemetry.metrics import CATALOGUE, Metrics
from dre.transports.delivery import deliver
from tests.conftest import RELEASE_REQ


def test_labels_are_closed_and_values_sanitized() -> None:
    m = Metrics()
    with pytest.raises(ValueError, match="not an allowed"):
        m.add("dre.requests", 1, {"request_id": "abc"})
    with pytest.raises(ValueError, match="not an allowed"):
        m.add("dre.requests", 1, {"client": "c1"})
    m.add("dre.cache.lookups", 1, {"kind": "https://example.org/a?q=secret", "outcome": "hit"})
    m.add("dre.cache.lookups", 1, {"kind": "what is quillon 4.2", "outcome": "hit"})
    snap = json.dumps(m.snapshot())
    assert "example.org" not in snap and "secret" not in snap and "quillon" not in snap
    assert m.value("dre.cache.lookups", kind="other") == 2


def test_counter_histogram_and_kinds() -> None:
    m = Metrics(buckets=(10, 100))
    with pytest.raises(ValueError, match="monotonic"):
        m.add("dre.requests", -1)
    with pytest.raises(ValueError, match="not a histogram"):
        m.observe("dre.requests", 1)
    m.add("dre.requests.in_flight", 1)
    m.add("dre.requests.in_flight", -1)
    assert m.value("dre.requests.in_flight") == 0
    for v in (5, 50, 500):
        m.observe("dre.request.duration", v, {"status": "COMPLETE"})
    (h,) = m.snapshot()["dre.request.duration"]
    assert h["count"] == 3 and h["buckets"] == {"10": 1, "100": 1, "+inf": 1}
    assert h["min"] == 5 and h["max"] == 500


def test_disabled_registry_records_nothing_and_sink_errors_are_contained() -> None:
    off = Metrics(enabled=False)
    off.add("dre.requests", 1, {"status": "COMPLETE"})
    assert off.snapshot() == {}
    m = Metrics()

    def broken(*_: Any) -> None:
        raise RuntimeError("exporter down")

    m.add_sink(broken)
    m.add("dre.requests", 1)  # must not raise
    assert m.value("dre.requests") == 1


@pytest.mark.anyio
async def test_engine_records_request_stage_cache_and_encoding_metrics(
    make_engine: Callable[..., ResearchEngine],
) -> None:
    e = make_engine(persistent=False)
    p1 = await e.research(RELEASE_REQ)
    p2 = await e.research(RELEASE_REQ)
    deliver(p2, "compact", scope="local", metrics=e.metrics)
    await e.aclose()
    m = e.metrics
    assert m.value("dre.requests", status=p1.status.value) == 2
    assert m.value("dre.requests.in_flight") == 0
    assert m.count("dre.request.duration") == 2
    assert m.count("dre.stage.duration", stage="PARALLEL_SEARCH") >= 1
    assert m.value("dre.cache.lookups", kind="search", outcome="miss") >= 1
    assert m.value("dre.cache.lookups", kind="search", outcome="hit") >= 1
    assert m.value("dre.cache.lookups", kind="document", outcome="hit") >= 1
    assert m.count("dre.search.duration", outcome="ok") >= 1
    assert m.count("dre.fetch.duration", outcome="ok") >= 1
    assert m.count("dre.extraction.duration", outcome="ok") >= 1
    assert m.count("dre.encoding.duration", representation="compact") == 1
    snap = json.dumps(m.snapshot())
    # privacy (V03 §23): no objective text, URL, request id or passage in any series
    for secret in ("Quillon", "://", p1.request_id, p1.evidence[0].passage[:30]):
        assert secret not in snap
    assert set(m.snapshot()) <= set(CATALOGUE)


@pytest.mark.anyio
async def test_provider_errors_and_budget_exhaustion_are_counted(
    make_engine: Callable[..., ResearchEngine],
) -> None:
    e = make_engine(persistent=False)
    e.provider.fail_queries = frozenset({"Quillon memory"})  # type: ignore[attr-defined]
    await e.research({"objective": "Quillon memory", "queries": ["Quillon memory"]})
    await e.aclose()
    assert e.metrics.value("dre.provider.errors", provider="fixture") == 1
    assert e.metrics.value("dre.requests", status="FAILED") == 1


def test_otel_bridge_exports_to_an_in_memory_reader() -> None:
    sdk = pytest.importorskip("opentelemetry.sdk.metrics")
    export = pytest.importorskip("opentelemetry.sdk.metrics.export")
    from dre.telemetry.otel import attach

    reader = export.InMemoryMetricReader()
    provider = sdk.MeterProvider(metric_readers=[reader])
    m = Metrics()
    assert attach(m, meter_provider=provider)
    m.add("dre.requests", 1, {"status": "COMPLETE", "profile": "quick"})
    m.observe("dre.request.duration", 42.0, {"status": "COMPLETE", "profile": "quick"})
    data = reader.get_metrics_data()
    points: dict[str, Any] = {}
    for rm in data.resource_metrics:
        for sm in rm.scope_metrics:
            assert sm.scope.name == "dre"
            for metric in sm.metrics:
                points[metric.name] = list(metric.data.data_points)
    (c,) = points["dre.requests"]
    assert c.value == 1 and dict(c.attributes) == {"status": "COMPLETE", "profile": "quick"}
    (h,) = points["dre.request.duration"]
    assert h.count == 1 and h.sum == 42.0
    provider.shutdown()
