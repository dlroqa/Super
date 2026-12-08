"""Query normalization, fingerprinting and protected deduplication (MASTER "Query planning").

Deduplication never merges queries merely because they look similar: dates, numbers,
versions/model identifiers, negations, units, names and required facts are
*protected*. Each decision is recorded with a reason and stable ordering.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Literal

_WS = re.compile(r"\s+")
_ASCII_CONTROL = re.compile(r"[\x00-\x1f\x7f]")  # Unicode category C within ASCII is exactly Cc
_TOKEN = re.compile(r"[\w][\w.\-+/]*", re.UNICODE)

STOPWORDS = frozenset(
    """a an and are as at be by do does for from how i in is it me of on or please tell that
    the this to was what when where which who why will with you your about find search
    look up information info can could would should give show explain
    """.split()
)
NEGATIONS = frozenset(
    ["not", "no", "without", "never", "none", "neither", "nor", "except", "excluding", "non"]
)
UNITS = frozenset(
    """km m cm mm kg g mg lb lbs oz mi ft in mph kph kmh gb mb kb tb gbps mbps ghz mhz w kw
    mw v mah wh kwh c f k usd eur gbp jpy cny % percent ms s sec min h hr hrs
    """.split()
)
_NUMBER = re.compile(r"^[+-]?\d[\d,]*(\.\d+)?%?$")
_YEAR = re.compile(r"^(1[5-9]\d\d|2[01]\d\d)$")
_VERSION = re.compile(r"^(v?\d+(\.\d+)+[a-z0-9]*|[a-z]+[-_]?\d+[\w.\-]*|\d+[a-z]+[\w.\-]*)$", re.IGNORECASE)
_MONTHS = frozenset(
    """january february march april may june july august september october november december
    jan feb mar apr jun jul aug sep sept oct nov dec
    """.split()
)


def normalize_query(text: str) -> str:
    """Unicode NFKC + whitespace normalization; preserves case for execution."""
    t = unicodedata.normalize("NFKC", text)
    if t.isascii():  # fast path, same result (REG-030): the per-character loop dominated CPU
        t = _ASCII_CONTROL.sub(" ", t)
    else:
        t = "".join(ch if unicodedata.category(ch)[0] != "C" else " " for ch in t)
    return _WS.sub(" ", t).strip()


def tokens(text: str) -> list[str]:
    return [m.group(0).strip(".-/").casefold() for m in _TOKEN.finditer(normalize_query(text))]


def fingerprint(text: str) -> str:
    canon = " ".join(tokens(text))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]


def protected_entities(text: str) -> frozenset[str]:
    """Return tokens that must match exactly for two queries to be merged."""
    out: set[str] = set()
    raw_tokens = [m.group(0) for m in _TOKEN.finditer(normalize_query(text))]
    for i, raw in enumerate(raw_tokens):
        tok = raw.strip(".-/")
        low = tok.casefold()
        if not low:
            continue
        if low in NEGATIONS:
            out.add(f"neg:{low}")
        elif _YEAR.match(low):
            out.add(f"year:{low}")
        elif _NUMBER.match(low):
            out.add(f"num:{low.replace(',', '')}")
        elif low in _MONTHS:
            out.add(f"month:{low[:3]}")
        elif low in UNITS and i > 0 and _NUMBER.match(raw_tokens[i - 1].strip(".-/")):
            out.add(f"unit:{low}")
        elif _VERSION.match(low) and any(c.isdigit() for c in low):
            out.add(f"ver:{low}")
        elif tok[:1].isupper() and i > 0 and low not in STOPWORDS:
            # capitalised non-initial token: likely a name / place / product
            out.add(f"name:{low}")
    return frozenset(out)


def content_terms(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOPWORDS and len(t) > 1]


_SUFFIXES = (
    "ations",
    "ation",
    "tions",
    "tion",
    "ings",
    "ing",
    "edly",
    "ies",
    "ied",
    "ed",
    "es",
    "ly",
    "s",
    "e",
)


def stem(word: str) -> str:
    """Light, deterministic suffix stripping (no linguistic model)."""
    w = word.casefold()
    if any(c.isdigit() for c in w):
        return w
    for suf in _SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def index_terms(text: str) -> list[str]:
    """Stemmed content terms used for lexical ranking (BM25)."""
    return [stem(t) for t in content_terms(text)]


def jaccard(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa and not sb:
        return 1.0
    return len(sa & sb) / len(sa | sb)


Decision = Literal["retain", "merge", "reject"]


@dataclass(frozen=True)
class QueryDecision:
    query: str
    fingerprint: str
    decision: Decision
    reason: str
    merged_into: str | None = None


@dataclass
class QueryPlan:
    executed_history: list[str] = field(default_factory=list)
    decisions: list[QueryDecision] = field(default_factory=list)


LEXICAL_MERGE_THRESHOLD = 0.9


def deduplicate(
    candidates: list[str],
    *,
    history_fingerprints: set[str] | None = None,
    protected_terms: list[str] | None = None,
) -> tuple[list[str], list[QueryDecision]]:
    """Deduplicate queries in input order (stable). Returns retained queries and decisions.

    * exact fingerprint match -> merge (or reject if already executed in an earlier round)
    * lexical Jaccard >= 0.9 *and* identical protected entities -> merge
    * otherwise retain; high similarity with differing protected entities is recorded.
    """
    history = set(history_fingerprints or ())
    extra_protected = [t.casefold() for t in (protected_terms or [])]
    retained: list[str] = []
    retained_meta: list[tuple[str, list[str], frozenset[str]]] = []
    decisions: list[QueryDecision] = []
    for raw in candidates:
        q = normalize_query(raw)
        if not q:
            decisions.append(QueryDecision(raw, "", "reject", "empty_after_normalization"))
            continue
        fp = fingerprint(q)
        if fp in history:
            decisions.append(QueryDecision(q, fp, "reject", "already_executed"))
            continue
        prot_values = {p.split(":", 1)[1] for p in protected_entities(q)}
        # similarity is measured on non-protected terms; protected ones are compared exactly
        terms = [t for t in content_terms(q) if t not in prot_values]
        prot = protected_entities(q) | frozenset(
            f"fact:{t}" for t in extra_protected if t and t in q.casefold()
        )
        merged = False
        retain_reason = "unique"
        for kept_q, kept_terms, kept_prot in retained_meta:
            if fingerprint(kept_q) == fp:
                decisions.append(QueryDecision(q, fp, "merge", "exact_fingerprint_match", kept_q))
                merged = True
                break
            sim = jaccard(terms, kept_terms)
            if sim >= LEXICAL_MERGE_THRESHOLD:
                if prot == kept_prot:
                    decisions.append(
                        QueryDecision(q, fp, "merge", f"lexical_similarity={sim:.2f};protected_equal", kept_q)
                    )
                    merged = True
                    break
                retain_reason = f"lexical_similarity={sim:.2f};protected_entity_mismatch"
        if merged:
            continue
        retained.append(q)
        retained_meta.append((q, terms, prot))
        decisions.append(QueryDecision(q, fp, "retain", retain_reason))
    return retained, decisions


MAX_DERIVED_QUERY_TERMS = 16


def derive_query(objective: str) -> str:
    """Build a bounded keyword query from the objective (deterministic, no LLM; INV-003)."""
    norm = normalize_query(objective)
    raw = [m.group(0) for m in _TOKEN.finditer(norm)]
    kept: list[str] = []
    seen: set[str] = set()
    for tok in raw:
        low = tok.casefold()
        if (low in STOPWORDS and low not in NEGATIONS) or low in seen:
            continue
        seen.add(low)
        kept.append(tok)
        if len(kept) >= MAX_DERIVED_QUERY_TERMS:
            break
    return " ".join(kept) if kept else norm[:256]


def plan_initial_queries(
    objective: str, explicit: list[str] | None, required_facts: list[str] | None
) -> list[str]:
    """Candidate queries before deduplication; the engine applies (and discloses) budget truncation."""
    if explicit:
        return list(explicit)
    base = derive_query(objective)
    cands = [base]
    for fact in required_facts or []:
        cands.append(f"{base} {normalize_query(fact)}")
    return cands


def expansion_queries(objective: str, unresolved_facts: list[str]) -> list[str]:
    base_terms = derive_query(objective).split()[:8]
    return [normalize_query(" ".join([*base_terms, fact])) for fact in unresolved_facts]


_DEEP_HINTS = ("compare", "comparison", " vs ", "versus", "history of", "timeline", "survey", "pros and cons")
_QUICK_HINTS = ("what is", "who is", "define", "definition", "capital of", "when was", "when did")


def select_profile(objective: str, n_queries: int, n_facts: int) -> Literal["quick", "standard", "deep"]:
    """Deterministic automatic profile selection (no model involved)."""
    low = f" {normalize_query(objective).casefold()} "
    if n_facts >= 6 or n_queries >= 5 or (any(h in low for h in _DEEP_HINTS) and n_facts >= 2):
        return "deep"
    if (
        n_facts == 0
        and n_queries <= 1
        and len(content_terms(objective)) <= 8
        and any(h in low for h in _QUICK_HINTS)
    ):
        return "quick"
    return "standard"
