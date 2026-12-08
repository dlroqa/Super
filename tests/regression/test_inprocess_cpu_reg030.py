"""REG-030: in-process CPU grew with facts x passages x rounds (REQ-BUD-004, ADR-0026).

``benchmarks/eval_inprocess_cpu.py`` (deep mode, 20 facts, 2,000,000-character pages) measured
355 s of service-thread CPU for one request. The deep profile allows 12 s of CPU and a 45 s
deadline, and nothing stopped the in-process stages. Causes:

- ``fact_resolved_by`` re-tokenized and re-stemmed the passage for every fact;
- ``simhash`` did 64 Python bit operations per shingle, and ran again every round;
- ``normalize_query`` ran a per-character Unicode category loop.

The fixes must not change any result. These tests compare the new implementations with
verbatim copies of the old ones (reference oracles) on every fixture document and on
adversarial text, then check that the worst case is bounded.
"""

from __future__ import annotations

import hashlib
import random
import re
import unicodedata
from collections.abc import Iterable

import pytest

from dre.evidence import coverage
from dre.evidence.coverage import SLOT_WORDS, assess, fact_resolved_by, without_absence_statements
from dre.evidence.dedup import simhash
from dre.evidence.extraction import segment
from dre.query import planner
from dre.query.planner import content_terms, normalize_query, protected_entities, stem, tokens
from tests.conftest import REPO

_SENT = coverage._SENT  # same sentence splitter the old code used


# ------------------------------------------------------------------ reference oracles (pre-REG-030)
def old_normalize_query(text: str) -> str:
    t = unicodedata.normalize("NFKC", text)
    t = "".join(ch if unicodedata.category(ch)[0] != "C" else " " for ch in t)
    return planner._WS.sub(" ", t).strip()


def old_simhash(text: str) -> int:
    toks = tokens(text)
    shingles: Iterable[str] = (
        (" ".join(toks[i : i + 3]) for i in range(len(toks) - 2)) if len(toks) >= 3 else toks
    )
    v = [0] * 64
    for sh in shingles:
        h = int.from_bytes(hashlib.blake2b(sh.encode("utf-8"), digest_size=8).digest(), "big")
        for bit in range(64):
            v[bit] += 1 if (h >> bit) & 1 else -1
    out = 0
    for bit in range(64):
        if v[bit] > 0:
            out |= 1 << bit
    return out


def old_fact_resolved_by(fact: str, passage: str) -> bool:
    terms = content_terms(fact)
    if not terms:
        return False
    lexical = {stem(t) for t in terms if t not in SLOT_WORDS}
    rest = without_absence_statements(passage)
    if rest != " ".join(s for s in _SENT.split(passage) if s.strip()):
        if not rest:
            return False
        if lexical:
            rest_toks = {stem(t) for t in content_terms(rest)}
            if len(lexical & rest_toks) / len(lexical) < 0.5:
                return False
    slot_checks = [SLOT_WORDS[t] for t in terms if t in SLOT_WORDS]
    if not all(check(rest) for check in slot_checks):
        return False
    if lexical:
        ptoks = {stem(t) for t in content_terms(passage)}
        hit = len(lexical & ptoks) / len(lexical)
        if hit < (1.0 if len(lexical) <= 3 else 0.8):
            return False
    elif not slot_checks:
        return False
    all_toks = {t.replace(",", "") for t in tokens(rest)}
    prot = [p.split(":", 1)[1] for p in protected_entities(fact) if not p.startswith(("name:", "month:"))]
    return all(v in all_toks for v in prot)


# ------------------------------------------------------------------ corpus
def _fixture_texts() -> list[str]:
    out = []
    for d in ("corpus", "corpus_primary", "corpus_reg015"):
        for p in sorted((REPO / "tests" / "fixtures" / d).glob("*.html")):
            raw = p.read_text(encoding="utf-8", errors="replace")
            out.append(re.sub(r"<[^>]+>", " ", raw))
    return out


ADVERSARIAL = [
    "",
    "   ",
    "a",
    "a b",
    "The price has not been published. It costs $40.",
    "What is the maximum temperature of the Q9? It is 85 C.",
    "Release date TBA.",
    "Version 4.2 was released on 2025-06-03; 4.1 on March 3, 2024.",
    "Quillon 4.2 does not support v1. Price: 1,299 USD.",
    "ctrl\x00chars\x07here\x1f and \x7f del",
    "unicode​zero width  sep café naïve 東京 ﻿bom",
    "ﬁligature ① ＦＵＬＬ width",
    "repeat " * 50,
]
FACTS = [
    "Quillon 4.2 release date",
    "Brindle pricing per month",
    "maximum operating temperature",
    "version",
    "price",
    "4.2 does not support v1",
    "number of replicas 3",
    "the",
    "",
]


def _passages() -> list[str]:
    ps = [p.text for t in _fixture_texts() for p in segment(t, min_chars=40, max_chars=1200)]
    rng = random.Random(30)
    alphabet = "abc XYZ 0123456789.,;:?!$€-/\n\t\x00​ é東"
    ps += ["".join(rng.choice(alphabet) for _ in range(rng.randint(0, 300))) for _ in range(200)]
    return ps + ADVERSARIAL


def test_normalize_query_identical() -> None:
    for text in [*_fixture_texts(), *_passages()]:
        assert normalize_query(text) == old_normalize_query(text), repr(text[:80])


def test_simhash_identical() -> None:
    for text in [*_fixture_texts(), *_passages()]:
        assert simhash(text) == old_simhash(text), repr(text[:80])


def test_fact_resolution_identical() -> None:
    passages = _passages()
    resolved = 0
    for fact in FACTS:
        for p in passages:
            new = fact_resolved_by(fact, p)
            assert new == old_fact_resolved_by(fact, p), (fact, p[:120])
            resolved += new
    assert resolved > 0  # the comparison is not vacuous


def test_assess_identical() -> None:
    passages = _passages()
    old_res = [f for f in FACTS if any(old_fact_resolved_by(f, p) for p in passages)]
    res, unres = assess(FACTS, passages)
    assert res == old_res and unres == [f for f in FACTS if f not in old_res]


@pytest.mark.slow
def test_worst_case_inprocess_cpu_is_bounded(record_property: pytest.RecordProperty) -> None:
    """Full-size deep worst case (20 pages x 2,000,000 characters, 20 facts) stays within the deep
    CPU budget (12 s). It was 355 s before REG-030, and is ~4.8 s locally after."""
    import importlib.util
    import sys

    import anyio

    spec = importlib.util.spec_from_file_location(
        "eval_inprocess_cpu", REPO / "benchmarks/eval_inprocess_cpu.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rep = anyio.run(mod.measure, 1)
    run = rep["runs"][0]
    record_property("inprocess_cpu_ms", run["main_thread_cpu_ms"])
    print(f"REG-030 worst case: {run}", file=sys.stderr)
    assert run["documents"] == 20 and rep["inputs"]["chars_per_page"] == 2_000_000
    assert run["main_thread_cpu_ms"] < 12_000, rep
