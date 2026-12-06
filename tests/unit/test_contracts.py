import pytest
from pydantic import ValidationError

from dre.contracts.models import EvidencePacket, ResearchRequest, tool_input_schema, tool_output_schema


def test_defaults() -> None:
    r = ResearchRequest(objective="x")
    assert (r.mode, r.freshness, r.queries, r.max_evidence_tokens) == ("auto", "any", None, None)


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"objective": ""},
        {"objective": "   "},
        {"objective": "x" * 8193},
        {"objective": "x", "queries": ["q"] * 7},
        {"objective": "x", "required_facts": ["f"] * 21},
        {"objective": "x", "max_evidence_tokens": 255},
        {"objective": "x", "max_evidence_tokens": 8001},
        {"objective": "x", "mode": "turbo"},
        {"objective": "x", "freshness": "hour"},
        {"objective": "x", "language": "english!"},
        {"objective": "x", "region": "USA"},
        {"objective": "x", "queries": ["q" * 513]},
        {"objective": "x", "unknown_field": 1},
    ],
)
def test_rejects_invalid(payload: dict) -> None:
    with pytest.raises(ValidationError):
        ResearchRequest.model_validate(payload)


def test_accepts_bounds() -> None:
    ResearchRequest(
        objective="x" * 8192,
        queries=["q"] * 6,
        required_facts=["f"] * 20,
        max_evidence_tokens=8000,
        language="en-US",
        region="us",
        mode="deep",
        freshness="week",
    )


def test_schemas_reject_unknown_fields_and_bound_collections() -> None:
    s = tool_input_schema()
    assert s["additionalProperties"] is False
    assert s["required"] == ["objective"]
    assert s["properties"]["objective"]["maxLength"] == 8192
    out = tool_output_schema()
    assert set(out["required"]) >= {"request_id", "status", "evidence", "sources", "coverage", "metrics"}
    assert out["properties"]["schema_version"]["default"] == "1.0"
    assert set(EvidencePacket.model_fields) == {
        "schema_version",
        "request_id",
        "status",
        "objective",
        "retrieved_at",
        "evidence",
        "sources",
        "coverage",
        "limitations",
        "metrics",
    }
