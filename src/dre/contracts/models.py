"""Versioned public contracts shared by every transport (INV-004, MASTER "Evidence contract").

These Pydantic models are the single source of truth for the MCP tool input/output
schemas, the REST body, the SDK and the CLI. Unknown fields are rejected and every
string/collection is bounded.
"""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

SCHEMA_VERSION = "1.0"

Mode = Literal["auto", "quick", "standard", "deep"]
Profile = Literal["quick", "standard", "deep"]
Freshness = Literal["any", "day", "week", "month", "year"]

QueryStr = Annotated[str, StringConstraints(min_length=1, max_length=512, strip_whitespace=True)]
FactStr = Annotated[str, StringConstraints(min_length=1, max_length=256, strip_whitespace=True)]


class ResearchStatus(enum.StrEnum):
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class ResearchRequest(BaseModel):
    """Input of the single public research tool ``dre_web_research``."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    objective: str = Field(
        min_length=1,
        max_length=8192,
        description="What the host needs to know. The backend plans, retrieves and selects evidence for it.",
    )
    queries: list[QueryStr] | None = Field(
        default=None, max_length=6, description="Optional explicit search queries (max 6)."
    )
    mode: Mode = Field(default="auto", description="Effort profile; 'auto' selects deterministically.")
    freshness: Freshness = Field(default="any", description="Required recency of sources.")
    required_facts: list[FactStr] | None = Field(
        default=None, max_length=20, description="Facts the evidence must cover (max 20)."
    )
    max_evidence_tokens: int | None = Field(
        default=None,
        ge=256,
        le=8000,
        description=(
            "Remaining context allowance for the whole serialized result. Server default is conservative."
        ),
    )
    language: Annotated[str, StringConstraints(pattern=r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})?$")] | None = (
        Field(default=None, description="BCP-47 style language tag, e.g. 'en' or 'en-US'.")
    )
    region: Annotated[str, StringConstraints(pattern=r"^[A-Za-z]{2}$")] | None = Field(
        default=None, description="ISO 3166-1 alpha-2 region code."
    )

    @field_validator("objective")
    @classmethod
    def _objective_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("objective must not be blank")
        return v


class EvidenceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    source_id: str
    passage: str
    relevance_score: float
    compressed: bool
    snippet_only: bool


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    url: str
    title: str
    published_at: str | None
    retrieved_at: str
    content_hash: str | None = Field(
        description="SHA-256 of the extracted document text; null when only a search snippet was used."
    )


class Coverage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resolved_facts: list[str]
    unresolved_facts: list[str]


class Metrics(BaseModel):
    model_config = ConfigDict(extra="forbid")

    queries_executed: int
    pages_fetched: int
    cache_hits: int
    evidence_tokens: int
    elapsed_ms: int


class EvidencePacket(BaseModel):
    """Versioned structured result. Every passage traces to a source (INV-008)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = SCHEMA_VERSION
    request_id: str
    status: ResearchStatus
    objective: str
    retrieved_at: str
    evidence: list[EvidenceItem]
    sources: list[Source]
    coverage: Coverage
    limitations: list[str]
    metrics: Metrics

    def to_compact_json(self) -> str:
        return self.model_dump_json(exclude_none=False, by_alias=True)


class SearchResult(BaseModel):
    """Typed provider result (MASTER "Provider and scheduling")."""

    model_config = ConfigDict(extra="forbid")

    url: str
    title: str
    snippet: str
    provider: str
    rank: int
    published_at: datetime | None = None
    retrieved_at: datetime
    query: str
    metadata: dict[str, str] = Field(default_factory=dict)


def tool_input_schema() -> dict[str, object]:
    return ResearchRequest.model_json_schema()


def tool_output_schema() -> dict[str, object]:
    return EvidencePacket.model_json_schema()
