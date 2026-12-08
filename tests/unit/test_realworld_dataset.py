"""realworld_v1 dataset integrity and provenance (V05-RC §17-§19)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "benchmarks/datasets/realworld_v1"
PROVENANCE = {
    "id",
    "file",
    "source_url",
    "publisher",
    "title",
    "retrieved",
    "reuse_class",
    "licence",
    "terms_reference",
    "reuse_basis",
    "attribution",
    "sha256",
    "bytes",
    "stored_scope",
    "modifications",
}


def test_every_stored_file_matches_its_recorded_hash_and_provenance() -> None:
    src = json.loads((DATA / "sources.json").read_text())
    assert src["excluded"], "exclusions must be documented"
    for s in src["sources"]:
        assert set(s) >= PROVENANCE, s["id"]
        assert s["reuse_class"] in {"public-domain", "open-licence"}
        assert hashlib.sha256((DATA / "corpus" / s["file"]).read_bytes()).hexdigest() == s["sha256"]
    stored = {p.name for p in (DATA / "corpus").iterdir()} - {"index.json"}
    assert stored == {s["file"] for s in src["sources"]}  # nothing unaccounted for


def test_objectives_reference_indexed_documents_and_are_partitioned() -> None:
    urls = {d["url"] for d in json.loads((DATA / "corpus/index.json").read_text())["documents"]}
    objs = [json.loads(x) for x in (DATA / "objectives.jsonl").read_text().splitlines() if x.strip()]
    assert len(objs) == len({o["id"] for o in objs}) == 32
    assert {o["partition"] for o in objs} == {"calibration", "heldout"}
    for o in objs:
        assert set(o["primary"]) <= urls
        assert bool(o["expected"]) != bool(o.get("expect_insufficient"))
    assert (DATA / "NOTICE.md").is_file()
