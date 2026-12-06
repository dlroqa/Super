"""Optional OpenTelemetry bridge for :class:`dre.telemetry.metrics.Metrics` (ADR-0018).

``attach(metrics)`` forwards every record to OpenTelemetry instruments created from the global
``MeterProvider`` (or the one given). DRE never configures an exporter or sends data anywhere
itself. The operator installs and configures an OpenTelemetry SDK and exporter, for example
the OTLP exporter pointed at a local collector. With only ``opentelemetry-api`` installed (it
comes with the MCP SDK) the global provider is a no-op.

Only the low-cardinality labels already validated by the registry are exported. No request
ids, client ids, objectives, queries, URLs or evidence text.
"""

from __future__ import annotations

from typing import Any

from dre.telemetry import get_logger
from dre.telemetry.metrics import CATALOGUE, Metrics

INSTRUMENTATION_SCOPE = "dre"


def attach(metrics: Metrics, meter_provider: Any | None = None) -> bool:
    """Bridge ``metrics`` to OpenTelemetry. Returns False (and logs) if the API is unavailable."""
    try:
        from opentelemetry import metrics as otel_metrics
    except ImportError:  # pragma: no cover - opentelemetry-api ships with the MCP SDK
        get_logger().warning("telemetry.otel.enabled is set but opentelemetry-api is not installed")
        return False
    from dre import __version__

    meter = (meter_provider or otel_metrics.get_meter_provider()).get_meter(
        INSTRUMENTATION_SCOPE, __version__
    )
    instruments: dict[str, Any] = {}
    for name, (kind, unit, desc) in CATALOGUE.items():
        if kind == "counter":
            instruments[name] = meter.create_counter(name, unit=unit, description=desc)
        elif kind == "updown":
            instruments[name] = meter.create_up_down_counter(name, unit=unit, description=desc)
        else:
            instruments[name] = meter.create_histogram(name, unit=unit, description=desc)

    def sink(name: str, kind: str, value: float, labels: dict[str, str]) -> None:
        inst = instruments[name]
        if kind == "histogram":
            inst.record(value, attributes=labels)
        else:
            inst.add(value, attributes=labels)

    metrics.add_sink(sink)
    return True
