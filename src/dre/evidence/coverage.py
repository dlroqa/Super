"""Coverage assessment (heuristic, NOT factual proof; MASTER "Budgets").

A required fact counts as resolved when at least one selected passage contains its
significant terms (all of them for facts with <= 3 terms, >= 80% otherwise, compared
after light suffix stemming), and the fact's protected entities (numbers, years,
versions, negations) all appear verbatim.

Generic *slot* words in a fact ("date", "price", "size", ...) are satisfied by a value
of that kind in the passage (a year/month for dates, a number for quantities, a
currency amount for prices) rather than by the literal word.

Non-answer sentences never resolve a fact, because they name it without giving it (REG-025):

- statements that the information is *not available* ("X has not published the maximum
  temperature", "the price remains undisclosed", "release date TBA");
- *question echoes* with no standalone number ("What is the maximum operating temperature of
  the Q9?", "our take on what is the maximum temperature of the Q9").

Erring this way costs at most a deeper search; the opposite error reports COMPLETE for an
unanswerable question.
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


# statements that a value is not (yet) available; deliberately excludes "released"/"supported"
# so that status and negation facts ("4.2 does not support v1") still resolve
_ABSENCE = re.compile(
    r"\b(?:has|have|had)\s+not\s+(?:yet\s+)?(?:been\s+)?"
    r"(?:published|announced|disclosed|revealed|confirmed|specified|stated|made\s+public|determined)\b"
    r"|\b(?:has|have|had)n't\s+(?:yet\s+)?(?:been\s+)?(?:published|announced|disclosed|revealed|confirmed)\b"
    r"|\b(?:did|does|do)\s+not\s+(?:publish|announce|disclose|reveal|specify|state)\b"
    r"|\b(?:is|are|was|were|remains?|remained)\s+(?:still\s+)?(?:unknown|undisclosed|unannounced|unconfirmed"
    r"|unpublished|unspecified|unclear|not\s+(?:yet\s+)?(?:known|public|published|disclosed|announced"
    r"|confirmed|specified))\b"
    r"|\bno\s+(?:official\s+)?(?:figures?|numbers?|data|details|information|date|value|price"
    r"|specifications?)\s+(?:has|have|had|was|were|is|are)\s+(?:yet\s+)?(?:been\s+)?"
    r"(?:published|announced|disclosed|given|provided|available|released)\b"
    r"|\bto\s+be\s+(?:announced|determined|confirmed)\b|\b(?:TBA|TBD|TBC)\b",
    re.IGNORECASE,
)
_QUESTION = re.compile(
    r"\?\s*$|\b(?:what|which|who|whom|when|where|why|how(?:\s+(?:many|much|long|large|big|fast|often|old))?)"
    r"(?:\s+[\w-]+){0,4}?\s+(?:is|are|was|were|does|do|did|will|would|can|could|should|has|have)\b",
    re.IGNORECASE,
)
_STANDALONE_NUMBER = re.compile(r"(?<![A-Za-z])\d")
_SENT = re.compile(r"(?<=[.!?;])\s+|\n+")


def _non_answer(sentence: str) -> bool:
    if _ABSENCE.search(sentence):
        return True
    return bool(_QUESTION.search(sentence)) and not _STANDALONE_NUMBER.search(sentence)


def without_absence_statements(passage: str) -> str:
    """The passage minus non-answer sentences (absence statements and question echoes)."""
    return " ".join(s for s in _SENT.split(passage) if s.strip() and not _non_answer(s))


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
    lexical = {stem(t) for t in terms if t not in SLOT_WORDS}
    rest = without_absence_statements(passage)
    if rest != " ".join(s for s in _SENT.split(passage) if s.strip()):
        # the passage says some information is not available (REG-025): the value must come
        # from the other sentences, and they must be about the fact (>= half of its terms)
        if not rest:
            return False
        if lexical:
            rest_toks = {stem(t) for t in content_terms(rest)}
            if len(lexical & rest_toks) / len(lexical) < 0.5:
                return False
    return _resolved(terms, lexical, fact, lexical_text=passage, value_text=rest)


def _resolved(terms: list[str], lexical: set[str], fact: str, *, lexical_text: str, value_text: str) -> bool:
    slot_checks = [SLOT_WORDS[t] for t in terms if t in SLOT_WORDS]
    if not all(check(value_text) for check in slot_checks):
        return False
    if lexical:
        ptoks = {stem(t) for t in content_terms(lexical_text)}
        hit = len(lexical & ptoks) / len(lexical)
        needed = 1.0 if len(lexical) <= 3 else 0.8
        if hit < needed:
            return False
    elif not slot_checks:
        return False
    all_toks = {t.replace(",", "") for t in tokens(value_text)}
    prot = [p.split(":", 1)[1] for p in protected_entities(fact) if not p.startswith(("name:", "month:"))]
    return all(v in all_toks for v in prot)


def assess(required_facts: list[str], passages: list[str]) -> tuple[list[str], list[str]]:
    resolved: list[str] = []
    unresolved: list[str] = []
    for fact in required_facts:
        (resolved if any(fact_resolved_by(fact, p) for p in passages) else unresolved).append(fact)
    return resolved, unresolved
