"""Compact evidence representation ``dre-compact/1`` (ADR-0015).

A deterministic projection of a validated canonical :class:`EvidencePacket` for model
consumption. Nothing is rewritten or generated: passages, URLs, titles, statuses, unresolved
facts and limitations are copied verbatim. Only structure is removed:

* ``sources`` becomes a table keyed by the canonical source id (the ids are not renumbered,
  so citations map one-to-one to the canonical packet);
* per-source ``retrieved_at`` is dropped when it equals the packet's ``retrieved_at``;
* ``published_at`` at exactly midnight UTC is written as a date;
* ``content_hash``, ``relevance_score`` (evidence order already is relevance order),
  ``metrics``, ``schema_version``, the objective echo and resolved facts stay in the canonical
  packet only;
* ``snippet_only`` and ``compressed`` appear only when true; empty lists are omitted;
* two purely operational limitation notes (query de-duplication count and the objective-echo
  note, which refers to a field compact does not carry) are left out. Every other limitation
  is kept verbatim.

The canonical packet stays the authoritative record. :func:`verify_projection` checks a
projection against its canonical packet and :func:`render` falls back to the canonical form,
rather than return a projection that fails the check.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from dre.contracts.models import EvidencePacket, ResearchStatus

COMPACT_FORMAT: Literal["dre-compact/1"] = "dre-compact/1"
Representation = Literal["full", "compact"]
REPRESENTATIONS: tuple[str, ...] = ("full", "compact")

# Limitations that describe pipeline bookkeeping, not the evidence. Anything not matched here is
# kept verbatim. Keep this list short and literal; adding to it is a reviewed contract change.
OPERATIONAL_LIMITATIONS = (
    re.compile(r"^\d+ duplicate quer(?:y|ies) merged before search\.$"),
    re.compile(r"^Objective echo shortened to \d+ of \d+ characters\.$"),
    # refers to metrics.evidence_tokens, which the compact form does not carry
    re.compile(r"^Token counts are conservative estimates \(UTF-8 bytes/3\) of the whole result\.$"),
)


class CompactSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str
    title: str
    published: str | None = None
    retrieved: str | None = None


class CompactEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    source: str
    text: str
    snippet_only: Literal[True] | None = None
    compressed: Literal[True] | None = None


class CompactPacket(BaseModel):
    """Model-facing projection of an evidence packet. Field order is the serialization order."""

    model_config = ConfigDict(extra="forbid")

    format: Literal["dre-compact/1"] = COMPACT_FORMAT
    request_id: str
    status: ResearchStatus
    retrieved: str
    evidence: list[CompactEvidence]
    sources: dict[str, CompactSource]
    unresolved_facts: list[str] | None = None
    limitations: list[str] | None = None

    def to_json(self) -> str:
        return self.model_dump_json(exclude_none=True)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_none=True)


def _seconds(ts: str) -> str:
    """Drop sub-second digits from an ISO timestamp (``...:07.758812Z`` -> ``...:07Z``)."""
    return re.sub(r"\.\d+(?=Z$|[+-]\d\d:\d\d$)", "", ts)


def _date_or_ts(ts: str | None) -> str | None:
    if ts is None:
        return None
    ts = _seconds(ts)
    return ts[:10] if ts.endswith("T00:00:00Z") else ts


def is_operational(limitation: str) -> bool:
    return any(p.match(limitation) for p in OPERATIONAL_LIMITATIONS)


def to_compact(packet: EvidencePacket) -> CompactPacket:
    retrieved = _seconds(packet.retrieved_at)
    sources: dict[str, CompactSource] = {}
    for s in packet.sources:  # every canonical source is kept, cited or not
        r = _seconds(s.retrieved_at)
        sources[s.id] = CompactSource(
            url=s.url,
            title=s.title,
            published=_date_or_ts(s.published_at),
            retrieved=None if r == retrieved else r,
        )
    evidence = [
        CompactEvidence(
            id=e.id,
            source=e.source_id,
            text=e.passage,
            snippet_only=True if e.snippet_only else None,
            compressed=True if e.compressed else None,
        )
        for e in packet.evidence
    ]
    limitations = [x for x in packet.limitations if not is_operational(x)]
    return CompactPacket(
        request_id=packet.request_id,
        status=packet.status,
        retrieved=retrieved,
        evidence=evidence,
        sources=sources,
        unresolved_facts=list(packet.coverage.unresolved_facts) or None,
        limitations=limitations or None,
    )


def verify_projection(packet: EvidencePacket, compact: CompactPacket) -> list[str]:
    """Errors if ``compact`` is not a faithful projection of ``packet`` (empty list = valid)."""
    errs: list[str] = []
    if compact.status != packet.status:
        errs.append("status differs")
    if compact.request_id != packet.request_id:
        errs.append("request_id differs")
    if [(e.id, e.source, e.text) for e in compact.evidence] != [
        (e.id, e.source_id, e.passage) for e in packet.evidence
    ]:
        errs.append("evidence ids, source links or passage text differ")
    flags = [(bool(e.snippet_only), bool(e.compressed)) for e in compact.evidence]
    if flags != [(e.snippet_only, e.compressed) for e in packet.evidence]:
        errs.append("snippet_only/compressed flags differ")
    canon_src = {s.id: s for s in packet.sources}
    if set(compact.sources) != set(canon_src):
        errs.append("source table differs")
    else:
        for sid, cs in compact.sources.items():
            s = canon_src[sid]
            if cs.url != s.url or cs.title != s.title:
                errs.append(f"source {sid} url/title differs")
            if _date_or_ts(s.published_at) != cs.published:
                errs.append(f"source {sid} publication date differs")
            r = cs.retrieved or compact.retrieved
            if r != _seconds(s.retrieved_at):
                errs.append(f"source {sid} retrieval time differs")
    if (compact.unresolved_facts or []) != list(packet.coverage.unresolved_facts):
        errs.append("unresolved facts differ")
    kept = compact.limitations or []
    expected = [x for x in packet.limitations if not is_operational(x)]
    if kept != expected:
        errs.append("limitations differ")
    return errs


class Rendered(BaseModel):
    """What a transport sends to the model: exactly one representation."""

    model_config = ConfigDict(extra="forbid")

    representation: Representation
    data: dict[str, Any]
    text: str
    fallback_reason: str | None = None


def render(packet: EvidencePacket, representation: str = "full") -> Rendered:
    """Serialize ``packet`` in the selected representation (default: canonical ``full``).

    A compact projection is returned only if it verifies against the canonical packet and is not
    larger than it, so it always fits the allowance the engine enforced on the canonical form
    (the token estimate is monotonic in serialized bytes). Otherwise the canonical packet is
    returned with ``fallback_reason`` set.
    """
    if representation not in REPRESENTATIONS:
        raise ValueError(f"representation must be one of {REPRESENTATIONS}")
    full_text = packet.to_compact_json()
    if representation == "full":
        return Rendered(representation="full", data=packet.model_dump(mode="json"), text=full_text)
    compact = to_compact(packet)
    text = compact.to_json()
    errs = verify_projection(packet, compact)
    if not errs and len(text.encode("utf-8")) > len(full_text.encode("utf-8")):
        errs = ["compact projection larger than canonical packet"]
    if errs:
        return Rendered(
            representation="full",
            data=packet.model_dump(mode="json"),
            text=full_text,
            fallback_reason="; ".join(errs),
        )
    return Rendered(representation="compact", data=compact.to_dict(), text=text)


def compact_output_schema() -> dict[str, object]:
    return CompactPacket.model_json_schema()


def citations(compact: dict[str, Any]) -> dict[str, str]:
    """Evidence id -> source URL, reconstructed from a compact packet (for software consumers)."""
    sources = compact.get("sources", {})
    return {e["id"]: sources[e["source"]]["url"] for e in compact.get("evidence", [])}
