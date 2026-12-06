"""Lightweight telemetry: structured stderr logging and per-request stage timings.

Logs always go to stderr (required for the MCP stdio transport). Query text is redacted
by default (``telemetry.redact_queries``). OpenTelemetry export is a later milestone.
"""

from __future__ import annotations

import json
import logging
import sys
import time
from dataclasses import dataclass, field

LOGGER_NAME = "dre"


def configure_logging(level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger(LOGGER_NAME)
    if not any(getattr(h, "_dre", False) for h in logger.handlers):
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        handler._dre = True  # type: ignore[attr-defined]
        logger.addHandler(handler)
    logger.setLevel(level.upper())
    logger.propagate = False
    return logger


def get_logger() -> logging.Logger:
    return logging.getLogger(LOGGER_NAME)


@dataclass
class RequestTrace:
    request_id: str
    stages: list[tuple[str, float]] = field(default_factory=list)
    counters: dict[str, int] = field(default_factory=dict)
    _t0: float = field(default_factory=time.monotonic)
    _last: float = field(default_factory=time.monotonic)

    def enter(self, state: str) -> None:
        now = time.monotonic()
        self.stages.append((state, round((now - self._t0) * 1000, 2)))
        self._last = now

    def inc(self, name: str, n: int = 1) -> None:
        self.counters[name] = self.counters.get(name, 0) + n

    def summary(self) -> str:
        return json.dumps(
            {"request_id": self.request_id, "states": [s for s, _ in self.stages], "counters": self.counters},
            separators=(",", ":"),
        )
