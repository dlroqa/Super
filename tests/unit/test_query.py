from dre.query.planner import (
    deduplicate,
    derive_query,
    fingerprint,
    normalize_query,
    protected_entities,
    select_profile,
)


def test_normalization_unicode_and_whitespace() -> None:
    assert normalize_query("  Ｑuillon  4.2\n\trelease ") == "Quillon 4.2 release"
    assert fingerprint("Quillon 4.2 RELEASE") == fingerprint("quillon   4.2 release")


def test_exact_duplicates_merged_with_reason() -> None:
    kept, decisions = deduplicate(["Quillon 4.2 release", "quillon 4.2  RELEASE"])
    assert kept == ["Quillon 4.2 release"]
    assert decisions[1].decision == "merge" and decisions[1].reason == "exact_fingerprint_match"


def test_protected_entities_block_merge() -> None:
    pairs = [
        ("quillon 4.2 release notes", "quillon 4.1 release notes"),  # versions
        ("python release schedule 2024", "python release schedule 2025"),  # years
        ("quillon supports windows arm", "quillon not supports windows arm"),  # negation
        ("battery capacity 5000 mAh phone", "battery capacity 4500 mAh phone"),  # numbers
    ]
    for a, b in pairs:
        kept, decisions = deduplicate([a, b])
        assert kept == [a, b], (a, b, decisions)


def test_high_similarity_mismatch_is_recorded() -> None:
    _, decisions = deduplicate(
        ["quillon 4.2 release notes changelog memory", "quillon 4.3 release notes changelog memory"]
    )
    assert "protected_entity_mismatch" in decisions[1].reason


def test_history_rejects_already_executed() -> None:
    kept, decisions = deduplicate(["a query"], history_fingerprints={fingerprint("A  query")})
    assert kept == [] and decisions[0].reason == "already_executed"


def test_protected_entity_kinds() -> None:
    ents = protected_entities("Is Quillon 4.2 not available in March 2025 for 16 GB?")
    assert {"num:4.2", "neg:not", "year:2025", "month:mar", "num:16", "unit:gb", "name:quillon"} <= ents
    assert "ver:2.0-rc1" in protected_entities("upgrade to 2.0-rc1") or "ver:v2.0.1" in protected_entities(
        "use v2.0.1"
    )


def test_derive_query_is_bounded_and_deterministic() -> None:
    long = "please tell me " + " ".join(f"term{i}" for i in range(100))
    q = derive_query(long)
    assert len(q.split()) == 16 and q == derive_query(long)
    assert "not" in derive_query("does quillon not support python 3.9").split()


def test_profile_selection_deterministic() -> None:
    assert select_profile("What is Quillon?", 0, 0) == "quick"
    assert select_profile("Quillon memory usage on large repos", 0, 2) == "standard"
    assert select_profile("compare quillon vs brindle history of releases", 0, 3) == "deep"
    assert select_profile("anything", 0, 6) == "deep"
