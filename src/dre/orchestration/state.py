"""Explicit observable pipeline state machine (MASTER "Pipeline and implementation requirements").

Transitions are validated against a fixed table; an illegal transition is a bug and
raises. The only cycle (QUERY_EXPANSION -> CHECK_CACHE) is bounded by the round budget,
which the engine enforces; there is no recursion.
"""

from __future__ import annotations

import enum
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise


class State(enum.StrEnum):
    RECEIVED = "RECEIVED"
    VALIDATE = "VALIDATE"
    ALLOCATE_BUDGET = "ALLOCATE_BUDGET"
    NORMALIZE_QUERIES = "NORMALIZE_QUERIES"
    DEDUPLICATE_QUERIES = "DEDUPLICATE_QUERIES"
    CHECK_CACHE = "CHECK_CACHE"
    PARALLEL_SEARCH = "PARALLEL_SEARCH"
    FUSE_RESULTS = "FUSE_RESULTS"
    RANK_CANDIDATES = "RANK_CANDIDATES"
    SELECT_SOURCES = "SELECT_SOURCES"
    PROGRESSIVE_EXTRACTION = "PROGRESSIVE_EXTRACTION"
    EXTRACT_EVIDENCE = "EXTRACT_EVIDENCE"
    DEDUPLICATE_EVIDENCE = "DEDUPLICATE_EVIDENCE"
    ASSESS_COVERAGE = "ASSESS_COVERAGE"
    QUERY_EXPANSION = "QUERY_EXPANSION"
    SELECT_FINAL_EVIDENCE = "SELECT_FINAL_EVIDENCE"
    COMPRESS_IF_NECESSARY = "COMPRESS_IF_NECESSARY"
    VALIDATE_INTEGRITY = "VALIDATE_INTEGRITY"
    BUILD_EVIDENCE_PACKET = "BUILD_EVIDENCE_PACKET"
    RETURN = "RETURN"
    # terminal
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


TERMINAL = frozenset(
    {
        State.COMPLETE,
        State.PARTIAL,
        State.INSUFFICIENT_EVIDENCE,
        State.BUDGET_EXHAUSTED,
        State.CANCELLED,
        State.FAILED,
    }
)

S = State
_LINEAR = [
    S.RECEIVED,
    S.VALIDATE,
    S.ALLOCATE_BUDGET,
    S.NORMALIZE_QUERIES,
    S.DEDUPLICATE_QUERIES,
    S.CHECK_CACHE,
    S.PARALLEL_SEARCH,
    S.FUSE_RESULTS,
    S.RANK_CANDIDATES,
    S.SELECT_SOURCES,
    S.PROGRESSIVE_EXTRACTION,
    S.EXTRACT_EVIDENCE,
    S.DEDUPLICATE_EVIDENCE,
    S.ASSESS_COVERAGE,
]
TRANSITIONS: dict[State, frozenset[State]] = {a: frozenset({b}) for a, b in pairwise(_LINEAR)}
TRANSITIONS[S.CHECK_CACHE] = frozenset({S.PARALLEL_SEARCH, S.FUSE_RESULTS})  # all queries served from cache
TRANSITIONS[S.ASSESS_COVERAGE] = frozenset({S.QUERY_EXPANSION, S.SELECT_FINAL_EVIDENCE})
TRANSITIONS[S.QUERY_EXPANSION] = frozenset({S.CHECK_CACHE, S.SELECT_FINAL_EVIDENCE})
TRANSITIONS[S.SELECT_FINAL_EVIDENCE] = frozenset({S.COMPRESS_IF_NECESSARY})
TRANSITIONS[S.COMPRESS_IF_NECESSARY] = frozenset({S.VALIDATE_INTEGRITY})
TRANSITIONS[S.VALIDATE_INTEGRITY] = frozenset({S.BUILD_EVIDENCE_PACKET})
TRANSITIONS[S.BUILD_EVIDENCE_PACKET] = frozenset({S.RETURN})
TRANSITIONS[S.RETURN] = TERMINAL
# Early exits: retrieval may be cut short (deadline/budget/cancel/failure) from any
# working state; the engine then still finalizes what it has.
_FINALIZE_FROM = set(_LINEAR[3:]) | {S.QUERY_EXPANSION}
for _s in _FINALIZE_FROM:
    TRANSITIONS[_s] = TRANSITIONS[_s] | {S.SELECT_FINAL_EVIDENCE}
for _s in list(TRANSITIONS):
    if _s not in TERMINAL and _s is not S.RETURN:
        TRANSITIONS[_s] = TRANSITIONS[_s] | {S.FAILED}
for _s in TERMINAL:
    TRANSITIONS[_s] = frozenset()


class IllegalTransition(RuntimeError):
    pass


@dataclass
class StateMachine:
    observer: Callable[[State], None] | None = None
    state: State = State.RECEIVED
    history: list[tuple[State, float]] = field(default_factory=list)
    _t0: float = field(default_factory=time.monotonic)

    def __post_init__(self) -> None:
        self.history.append((self.state, 0.0))
        if self.observer:
            self.observer(self.state)

    def to(self, new: State) -> None:
        if new not in TRANSITIONS.get(self.state, frozenset()):
            raise IllegalTransition(f"{self.state} -> {new}")
        self.state = new
        self.history.append((new, round((time.monotonic() - self._t0) * 1000, 3)))
        if self.observer:
            self.observer(new)

    @property
    def terminal(self) -> bool:
        return self.state in TERMINAL

    def path(self) -> list[str]:
        return [s.value for s, _ in self.history]
