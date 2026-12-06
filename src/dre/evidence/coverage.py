"""Coverage assessment (heuristic, NOT factual proof; MASTER "Budgets").

A required fact counts as resolved when at least one selected passage contains its
significant terms (all of them for facts with <= 3 terms, >= 80% otherwise, compared
after light suffix stemming), and the fact's protected entities (numbers, years,
versions, negations) all appear verbatim.

Generic *slot* words in a fact ("date", "price", "size", ...) are satisfied by a value
of that kind in the passage (a year/month for dates, a number for quantities, a
currency amount for prices) rather than by the literal word.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from dre.query.planner import content_terms, protected_entities, stem, tokens

_MONTH = re.compile(
    r"\b(jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|june?|july?|aug(ust)?|sep(t(ember)?)?|oct(ober)?|"
    r"nov(ember)?|dec(ember)?)\b",
    re.IGNORECASE,
)
_YEAR = re.compile(r"\b(1[5-9]\d\d|2[01]\d\d)\b")
_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_NUMBER = re.compile(r"\d")
_CURRENCY = re.compile(r"[$€£¥]\s?\d|\b\d[\d,.]*\s?(usd|eur|gbp|jpy|dollars?|euros?)\b", re.IGNORECASE)


def _has_date(text: str) -> bool:
    return bool(_ISO_DATE.search(text) or (_YEAR.search(text) and _MONTH.search(text)) or _YEAR.search(text))


SLOT_WORDS: dict[str, Callable[[str], bool]] = {
    "date": _has_date,
    "when": _has_date,
    "day": _has_date,
    "year": lambda t: bool(_YEAR.search(t)),
    "price": lambda t: bool(_CURRENCY.search(t)),
    "cost": lambda t: bool(_CURRENCY.search(t)),
    "pricing": lambda t: bool(_CURRENCY.search(t)),
    "number": lambda t: bool(_NUMBER.search(t)),
    "amount": lambda t: bool(_NUMBER.search(t)),
    "size": lambda t: bool(_NUMBER.search(t)),
    "percentage": lambda t: "%" in t or "percent" in t.casefold(),
    "count": lambda t: bool(_NUMBER.search(t)),
    "version": lambda t: bool(re.search(r"\d+\.\d+", t)),
}


def fact_resolved_by(fact: str, passage: str) -> bool:
    terms = content_terms(fact)
    if not terms:
        return False
    slot_checks = [SLOT_WORDS[t] for t in terms if t in SLOT_WORDS]
    lexical = {stem(t) for t in terms if t not in SLOT_WORDS}
    if not all(check(passage) for check in slot_checks):
        return False
    if lexical:
        ptoks = {stem(t) for t in content_terms(passage)}
        hit = len(lexical & ptoks) / len(lexical)
        needed = 1.0 if len(lexical) <= 3 else 0.8
        if hit < needed:
            return False
    elif not slot_checks:
        return False
    all_toks = {t.replace(",", "") for t in tokens(passage)}
    prot = [p.split(":", 1)[1] for p in protected_entities(fact) if not p.startswith(("name:", "month:"))]
    return all(v in all_toks for v in prot)


def assess(required_facts: list[str], passages: list[str]) -> tuple[list[str], list[str]]:
    resolved: list[str] = []
    unresolved: list[str] = []
    for fact in required_facts:
        (resolved if any(fact_resolved_by(fact, p) for p in passages) else unresolved).append(fact)
    return resolved, unresolved
