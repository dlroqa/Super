import pytest

from dre.orchestration.state import TERMINAL, TRANSITIONS, IllegalTransition, State, StateMachine


def test_happy_path_and_observer() -> None:
    seen: list[State] = []
    sm = StateMachine(observer=seen.append)
    for s in [
        State.VALIDATE,
        State.ALLOCATE_BUDGET,
        State.NORMALIZE_QUERIES,
        State.DEDUPLICATE_QUERIES,
        State.CHECK_CACHE,
        State.PARALLEL_SEARCH,
        State.FUSE_RESULTS,
        State.RANK_CANDIDATES,
        State.SELECT_SOURCES,
        State.PROGRESSIVE_EXTRACTION,
        State.EXTRACT_EVIDENCE,
        State.DEDUPLICATE_EVIDENCE,
        State.ASSESS_COVERAGE,
        State.QUERY_EXPANSION,
        State.CHECK_CACHE,
        State.FUSE_RESULTS,
        State.RANK_CANDIDATES,
        State.SELECT_SOURCES,
        State.PROGRESSIVE_EXTRACTION,
        State.EXTRACT_EVIDENCE,
        State.DEDUPLICATE_EVIDENCE,
        State.ASSESS_COVERAGE,
        State.SELECT_FINAL_EVIDENCE,
        State.COMPRESS_IF_NECESSARY,
        State.VALIDATE_INTEGRITY,
        State.BUILD_EVIDENCE_PACKET,
        State.RETURN,
        State.COMPLETE,
    ]:
        sm.to(s)
    assert sm.terminal and seen[0] is State.RECEIVED and seen[-1] is State.COMPLETE


def test_illegal_transition_raises() -> None:
    sm = StateMachine()
    with pytest.raises(IllegalTransition):
        sm.to(State.PARALLEL_SEARCH)


def test_terminal_states_have_no_exits_and_all_six_exist() -> None:
    assert {s.value for s in TERMINAL} == {
        "COMPLETE",
        "PARTIAL",
        "INSUFFICIENT_EVIDENCE",
        "BUDGET_EXHAUSTED",
        "CANCELLED",
        "FAILED",
    }
    assert all(TRANSITIONS[t] == frozenset() for t in TERMINAL)


def test_only_cycle_is_expansion_to_cache() -> None:
    back_edges = [
        (a, b)
        for a, outs in TRANSITIONS.items()
        for b in outs
        if list(State).index(b) < list(State).index(a) and b not in TERMINAL
    ]
    assert back_edges == [(State.QUERY_EXPANSION, State.CHECK_CACHE)]
