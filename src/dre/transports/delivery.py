"""Select and serialize the model-facing representation for a transport (ADR-0015).

Every transport sends exactly one representation of a research result: the canonical packet
(``full``, default) or its ``dre-compact/1`` projection. The research itself is identical; only
serialization differs. When compact is served and a canonical archive is configured, the
canonical packet is retained there, scoped to the caller.
"""

from __future__ import annotations

import time

from dre.config.settings import Settings
from dre.contracts.compact import REPRESENTATIONS, Rendered, render
from dre.contracts.models import EvidencePacket
from dre.evidence.archive import CanonicalArchive
from dre.telemetry import get_logger
from dre.telemetry.metrics import Metrics


def resolve_representation(value: str | None, settings: Settings) -> str:
    rep = (value or settings.defaults.representation.default).strip().lower()
    if rep not in REPRESENTATIONS:
        raise ValueError(f"representation must be one of {', '.join(REPRESENTATIONS)}")
    return rep


def archive_from_settings(settings: Settings) -> CanonicalArchive | None:
    cfg = settings.defaults.representation.canonical_archive
    if not cfg.dir:
        return None
    return CanonicalArchive(cfg.dir, max_packets_per_scope=cfg.max_packets_per_scope, max_age_s=cfg.max_age_s)


def deliver(
    packet: EvidencePacket,
    representation: str,
    *,
    scope: str,
    archive: CanonicalArchive | None = None,
    metrics: Metrics | None = None,
) -> Rendered:
    t0 = time.perf_counter()
    rendered = render(packet, representation)
    if metrics is not None:
        metrics.observe(
            "dre.encoding.duration",
            (time.perf_counter() - t0) * 1000,
            {
                "representation": rendered.representation,
                "outcome": "fallback" if rendered.fallback_reason else "ok",
            },
        )
    if rendered.fallback_reason:
        get_logger().warning(
            "request=%s compact projection rejected (%s); canonical packet sent",
            packet.request_id,
            rendered.fallback_reason,
        )
    if rendered.representation == "compact" and archive is not None:
        try:
            archive.store(scope, packet)
        except OSError as exc:  # retention is best effort; the answer is still delivered
            get_logger().warning("request=%s canonical archive write failed: %s", packet.request_id, exc)
    return rendered
