"""REG-045: evidence that only repeats the question must not resolve a required fact.

Found on the eval850_v1 calibration case ``e850-unan-012`` (mandatory closure report §7; the fix
is authorized by the defect resolution directive §11, judged on calibration and regression data
only). The objective "What is the default port of Yelomora?" was COMPLETE from a forum post:

- title "What is the default port of Yelomora?";
- passage "What is the default port of Yelomora? I have searched everywhere."

The question sentence was already recognized as a non-answer (REG-025). However, the final term
check used the stems of the whole passage, question included, and the page title, itself the
question, was accepted as the page's subject. All three fact terms "matched" although no
asserted sentence contained any of them.

The correction distinguishes:

- **questions from asserted facts:** fact terms count only from asserted sentences;
- **subject mentions from answers:** a question title asserts no subject (an absence statement
  still names its subject, so its terms count, as REG-025's passages require);
- **lexical overlap from support:** overlap with the question is not support.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from dre.evidence.coverage import fact_resolved_by, source_context

REPO = Path(__file__).resolve().parents[2]
ECHO_TITLE = "What is the default port of Yelomora?"
ECHO_URL = "https://forum.meruith.example/t/yelomora-0"
FACT = "Yelomora default port"


def _ctx(title: str = ECHO_TITLE, url: str = ECHO_URL) -> str:
    return source_context(title, url)


@pytest.mark.parametrize(
    "passage",
    [
        # e850-unan-012, verbatim: the question plus filler
        "What is the default port of Yelomora? I have searched everywhere.",
        # the other replies in the same thread
        "Following, I want to know too.",
        "No idea, sorry.",
        # the question plus a subject mention that gives no value
        "What is the default port of Yelomora? Yelomora is great.",
        # a subject mention under a question title
        "Yelomora is great, I use it every day.",
    ],
)
def test_question_echo_and_subject_mentions_do_not_resolve(passage: str) -> None:
    assert not fact_resolved_by(FACT, passage, _ctx())


@pytest.mark.parametrize(
    ("passage", "title", "url"),
    [
        # an answer under a question title (Q&A pages): asserted sentences carry the fact
        ("The default port of Yelomora is 7741.", ECHO_TITLE, ECHO_URL),
        # the answer after the echo, in the same passage
        ("What is the default port of Yelomora? The default port of Yelomora is 7741.", ECHO_TITLE, ECHO_URL),
        # an asserted (non-question) title still names the page's subject (REG-031)
        (
            "The default port is 7741.",
            "Yelomora configuration reference",
            "https://docs.yelomora.example/config",
        ),
        # the host names the subject even when the title is a question
        ("Its default port is 7741.", "What is the default port?", "https://yelomora.example/faq"),
    ],
)
def test_answers_still_resolve(passage: str, title: str, url: str) -> None:
    assert fact_resolved_by(FACT, passage, source_context(title, url))


def test_question_title_contributes_no_subject_terms() -> None:
    assert source_context(ECHO_TITLE, ECHO_URL) == source_context("", ECHO_URL)
    # an absence statement still asserts its subject (as in REG-025 passages), so it is kept
    assert "Yelomora" in source_context("Yelomora default port is not yet published", ECHO_URL)
    # a plain title is kept
    assert "Yelomora" in source_context("Yelomora configuration", ECHO_URL)


@pytest.mark.anyio
async def test_calibration_case_e850_unan_012_is_not_complete(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """End to end on the calibration case itself (never a validation case)."""
    import sys

    repo = REPO
    sys.path.insert(0, str(repo / "benchmarks"))
    try:
        import eval_850 as e850
    finally:
        sys.path.remove(str(repo / "benchmarks"))
    from dre.cache.store import Cache
    from dre.config.settings import load_settings
    from dre.orchestration.factory import create_engine

    (case,) = [c for c in e850.load_cases() if c["id"] == "e850-unan-012"]
    assert case["partition"] == "calibration"
    e850.check([case], tmp_path)
    eng = create_engine(
        load_settings(repo / "config", cache__enabled=False),
        backend="fixture",
        fixture_dir=tmp_path / case["shard"],
        cache=Cache(sqlite_path=None, l1_max_entries=0, enabled=False),
    )
    try:
        p = await eng.research(case["request"])
    finally:
        await eng.aclose()
    assert p.status != "COMPLETE"
    assert p.coverage.unresolved_facts == case["request"]["required_facts"]
