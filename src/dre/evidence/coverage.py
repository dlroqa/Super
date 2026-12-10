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

Objectives without required facts (REG-049) have nothing to resolve, so the engine can only
count sources. Source quantity alone must not establish sufficiency: a full-text source counts
toward the profile's source target only when its selected passages, page title and host
together contain at least half of the objective's distinct index terms
(:func:`addresses_objective`). This is the fact test above applied to the objective, with the
term bar lowered from all (or 80 %) to half, because an objective also carries instruction words
("overview", "compare", "pick") that a relevant page need not repeat. It is a lexical heuristic:
it rejects pages that share one generic word with the objective, not pages on a neighbouring
subject that share most of its words.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from urllib.parse import urlsplit

from dre.query.planner import STOPWORDS, UNITS, content_terms, index_terms, protected_entities, stem, tokens

_MONTH = re.compile(
    r"\b(jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|june?|july?|aug(ust)?|sep(t(ember)?)?|oct(ober)?|"
    r"nov(ember)?|dec(ember)?)\b",
    re.IGNORECASE,
)
_YEAR = re.compile(r"\b(1[5-9]\d\d|2[01]\d\d)\b")
_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_NUMBER = re.compile(r"\d")
# a currency sign not preceded by a letter or another sign: spreadsheet cell references such as
# "=Dates!$G$2" are not amounts (REG-041, realworld_v1 q27)
_CURRENCY = re.compile(
    r"(?<![A-Za-z$])[$€£¥]\s?\d|\b\d[\d,.]*\s?(usd|eur|gbp|jpy|dollars?|euros?)\b", re.IGNORECASE
)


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


def _question(sentence: str) -> bool:
    return bool(_QUESTION.search(sentence)) and not _STANDALONE_NUMBER.search(sentence)


def _non_answer(sentence: str) -> bool:
    return bool(_ABSENCE.search(sentence)) or _question(sentence)


def without_questions(passage: str) -> str:
    """The passage minus question echoes; absence statements stay (they still assert their
    subject, e.g. "Halcyon has not announced pricing" is about Halcyon) (REG-045)."""
    return " ".join(s for s in _SENT.split(passage) if s.strip() and not _question(s))


def without_absence_statements(passage: str) -> str:
    """The passage minus non-answer sentences (absence statements and question echoes)."""
    return " ".join(s for s in _SENT.split(passage) if s.strip() and not _non_answer(s))


def _has_date(text: str) -> bool:
    return bool(_ISO_DATE.search(text) or (_YEAR.search(text) and _MONTH.search(text)) or _YEAR.search(text))


_MONTH_NAME = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
    r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_DAY_DATE = re.compile(
    rf"\b(?:{_MONTH_NAME}\.?\s+(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?\b"
    rf"|(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH_NAME}\b"
    r"|\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b)",
    re.IGNORECASE,
)


def _has_day_date(text: str) -> bool:
    """A calendar date to the day (REG-031): "a date" is answered by a day, not by "December 2026"
    or a year echoed from the question; ``when`` and ``year`` still accept coarser values."""
    return bool(_ISO_DATE.search(text) or _DAY_DATE.search(text))


SLOT_WORDS: dict[str, Callable[[str], bool]] = {
    "date": _has_day_date,
    "when": _has_date,
    "day": _has_day_date,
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


# Facts naming a measurable quantity are answered by a number, never by the words alone
# (REG-031): without this, a heading or question echo containing "maximum frame length" resolved
# "LX-2 maximum frame length" with no value, and packets were COMPLETE with the value missing.
QUANTITY_WORDS = frozenset(
    """maximum minimum max min length size limit capacity throughput output consumption range
    distance rate timeout memory temperature power population budget quota yield expectancy
    connections speed weight height width depth duration frequency voltage life latency
    production inventories inventory demand supply exports imports sales revenue""".split()
)
# Flow quantities that share units and sentences in reports (REG-044, realworld_v1 q28): a number in
# a sentence naming one of them, but not the fact's own, is that other quantity's value
# ("crude oil inventories will increase in 2027, from 416 million barrels" for "U.S. crude oil
# production 2027 forecast"). Modifiers such as "maximum" or "rate" never disqualify a number.
COMPETING_QUANTITIES = frozenset(
    "production inventories inventory demand supply exports imports sales revenue consumption output".split()
)
# Facts asking for a person or organization are answered by a name, never by the words alone
# (V05-RC §14, discovery_v1 c04): "We report the first measurement of the orbit decay" matched the
# fact "first measurement of orbit decay" for the question "Who first measured ...?", with the
# authors in another passage, and the packet was COMPLETE without them.
AGENT_WORDS = frozenset({"who", "whom", "whose", "author", "authors", "creator", "creators", "inventor",
                         "founder", "founders", "discoverer"})  # fmt: skip
_NAME_PAIR = re.compile(r"\b([A-Z][\w'’-]+)\s+([A-Z][\w'’-]+)")


def _has_name(text: str, exclude: frozenset[str]) -> bool:
    """Two consecutive capitalized words that are not a function word plus a fact word."""
    for a, b in _NAME_PAIR.findall(text):
        if a.casefold() in STOPWORDS or a.casefold() in exclude or b.casefold() in exclude:
            continue
        return True
    return False


_DIGIT_START = re.compile(r"^[+-]?\d")
_YEAR_TOKEN = re.compile(r"^(1[5-9]\d\d|2[01]\d\d)$")
_ISO_TOKEN = re.compile(r"^\d{4}-\d{2}-\d{2}")


# "<comparative> than N" compares with N; it does not state the quantity (REG-041, realworld_v1
# q17: "a trace-id that is shorter than 16 bytes" resolved "trace-id size in bytes"). "more" and
# "less" are left out: "more than 400 users" is commonly the answer itself.
_COMPARATIVES = frozenset(
    """shorter longer smaller larger bigger greater higher lower wider narrower older newer earlier
    later faster slower heavier lighter""".split()
)


def _numbers(toks: list[str]) -> tuple[tuple[str, str], ...]:
    """Candidate quantity values in order, as (number, next token).

    Dates are excluded: ISO dates, a day or year next to a month name ("October 3", "3 October",
    "mid-December 2026"). Bare years are kept here and judged per fact (see ``resolves``).
    Numbers after "<comparative> than" are excluded (REG-041).
    """
    out: list[tuple[str, str]] = []
    for i, t in enumerate(toks):
        if not _DIGIT_START.match(t) or _ISO_TOKEN.match(t):
            continue
        if i >= 2 and toks[i - 1] == "than" and toks[i - 2] in _COMPARATIVES:
            continue
        prev = toks[i - 1] if i > 0 else ""
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        if _MONTH.search(prev) or _MONTH.fullmatch(nxt):
            continue
        out.append((t.replace(",", ""), nxt))
    return tuple(out)


@dataclass(frozen=True)
class FactView:
    """Everything coverage needs from a fact, computed once (REG-030)."""

    terms: tuple[str, ...]
    lexical: frozenset[str]
    slot_checks: tuple[Callable[[str], bool], ...]
    protected: tuple[str, ...]
    quantity: bool = False  # names a measurable quantity: a numeric value is required
    own_tokens: frozenset[str] = frozenset()  # numbers in the fact itself never answer it
    agent: bool = False  # asks who: a personal or organization name is required
    quantity_stems: frozenset[str] = frozenset()  # stems of the fact's own quantity words


@lru_cache(maxsize=256)  # facts are few (<= 20 per request) and short
def fact_view(fact: str) -> FactView:
    terms = tuple(content_terms(fact))
    return FactView(
        terms=terms,
        lexical=frozenset(stem(t) for t in terms if t not in SLOT_WORDS),
        slot_checks=tuple(SLOT_WORDS[t] for t in terms if t in SLOT_WORDS),
        protected=tuple(
            p.split(":", 1)[1] for p in protected_entities(fact) if not p.startswith(("name:", "month:"))
        ),
        quantity=any(t in QUANTITY_WORDS for t in terms),
        own_tokens=frozenset(t.replace(",", "") for t in tokens(fact)),
        agent=any(t in AGENT_WORDS for t in tokens(fact)),
        quantity_stems=frozenset(stem(t) for t in terms if t in QUANTITY_WORDS),
    )


@dataclass
class PassageView:
    """Everything coverage and scoring need from a passage, computed once (REG-030).

    Before, every (fact, passage) pair re-tokenized and re-stemmed the passage, which made
    in-process CPU grow with facts x passages x rounds (355 s for one worst-case request).
    """

    text: str
    tokens: list[str]  # planner.tokens(text)
    index_terms: list[str]  # stemmed content terms, in order (BM25 input)
    stems: frozenset[str]
    rest: str  # the passage minus non-answer sentences
    has_non_answer: bool
    rest_stems: frozenset[str]
    value_tokens: frozenset[str]  # tokens of ``rest``, thousands separators removed
    numbers: tuple[tuple[str, str], ...] = ()  # candidate quantity values in ``rest`` (REG-031)
    # stems of the source page's title and host: what the passage is about, not its value
    context_stems: frozenset[str] = frozenset()
    # stems of the passage minus question echoes: the terms the passage asserts (REG-045)
    asserted_stems: frozenset[str] = frozenset()
    _slots: dict[Callable[[str], bool], bool] = field(default_factory=dict)

    def slot(self, check: Callable[[str], bool]) -> bool:
        if check not in self._slots:
            self._slots[check] = check(self.rest)
        return self._slots[check]


def _content(toks: list[str]) -> list[str]:
    return [t for t in toks if t not in STOPWORDS and len(t) > 1]


def source_context(title: str, url: str) -> str:
    """The page-level subject of a passage: its document title and host labels (REG-031).

    An answer passage on a primary page often omits the subject ("Each project has a default
    quota of 10,000 requests per day" on docs.copperline.example, "Quotas"). Hyphenated labels
    also appear squashed ("harbor-db" -> "harbordb").

    A title that is a question asserts nothing, so it contributes no subject terms (REG-045,
    eval850_v1 calibration e850-unan-012: the forum title "What is the default port of Yelomora?"
    supplied every term of the fact "Yelomora default port")."""
    if title and _question(title):
        title = ""
    host = urlsplit(url).hostname or ""
    labels = [lb for lb in host.split(".")[:-1] if lb and lb != "www"]
    return " ".join([title, *labels, *(lb.replace("-", "") for lb in labels if "-" in lb)])


_BOUND_MAX = re.compile(r"\b(?:at\s+most|up\s+to|no\s+more\s+than|not\s+(?:to\s+)?exceed)\s+[+-]?\d", re.I)
_BOUND_MIN = re.compile(r"\b(?:at\s+least|no\s+(?:fewer|less)\s+than)\s+[+-]?\d", re.I)


def _bound_stems(text: str) -> frozenset[str]:
    """A numeric bound phrased without the word (REG-031): "at most 4096 connections" states a
    maximum, "at least 8 GB" a minimum. Only a phrase followed by a number counts."""
    out = set()
    if _BOUND_MAX.search(text):
        out.add(stem("maximum"))
    if _BOUND_MIN.search(text):
        out.add(stem("minimum"))
    return frozenset(out)


def passage_view(text: str, context: str = "") -> PassageView:
    toks = tokens(text)
    idx = [stem(t) for t in _content(toks)]
    rest = without_absence_statements(text)
    has_non_answer = rest != " ".join(s for s in _SENT.split(text) if s.strip())
    rest_toks = tokens(rest) if has_non_answer else None
    vtoks = rest_toks if rest_toks is not None else tokens(rest)
    if has_non_answer:
        no_q = without_questions(text)
        asserted = frozenset(stem(t) for t in _content(tokens(no_q))) | _bound_stems(no_q)
    else:
        asserted = frozenset(idx) | _bound_stems(text)
    return PassageView(
        text=text,
        tokens=toks,
        index_terms=idx,
        stems=frozenset(idx) | _bound_stems(text),
        rest=rest,
        has_non_answer=has_non_answer,
        rest_stems=(
            frozenset(stem(t) for t in _content(rest_toks)) if rest_toks is not None else frozenset(idx)
        )
        | _bound_stems(rest),
        value_tokens=frozenset(t.replace(",", "") for t in vtoks),
        numbers=_numbers(vtoks),
        context_stems=frozenset(stem(t) for t in content_terms(context)) if context else frozenset(),
        asserted_stems=asserted,
    )


_COMPETING_STEMS = frozenset(stem(w) for w in COMPETING_QUANTITIES)


@lru_cache(maxsize=4096)
def _sentence_numbers(rest: str) -> tuple[tuple[frozenset[str], tuple[tuple[str, str], ...]], ...]:
    """Per sentence of ``rest``: its competing-quantity stems and its candidate numbers."""
    out = []
    for sent in _SENT.split(rest):
        toks = tokens(sent)
        nums = _numbers(toks)
        if nums:
            out.append((frozenset(stem(t) for t in toks) & _COMPETING_STEMS, nums))
    return tuple(out)


def _has_quantity(fv: FactView, pv: PassageView) -> bool:
    if fv.quantity_stems:
        # REG-044: a number counts only in a sentence that does not name a different flow
        # quantity instead of the fact's own
        for competing, nums in _sentence_numbers(pv.rest):
            if competing - fv.quantity_stems and not (competing & fv.quantity_stems):
                continue
            if _any_quantity(fv, nums):
                return True
        return False
    return _any_quantity(fv, pv.numbers)


def _any_quantity(fv: FactView, numbers: tuple[tuple[str, str], ...]) -> bool:
    for n, nxt in numbers:
        if n in fv.own_tokens:
            continue
        # a bare year is a quantity only when a unit or the fact's own term follows ("2000 MW",
        # "2000 connections"), not in "in 2025" or "since 2019"
        if _YEAR_TOKEN.match(n) and not (nxt in UNITS or stem(nxt) in fv.lexical):
            continue
        return True
    return False


# words that turn a version into a different release (REG-041, realworld_v1 q24, q25): "3.13.0
# candidate 1: 2024-08-01" is the date of 3.13.0rc1, not of 3.13.0
PRE_RELEASE = frozenset("alpha beta candidate rc preview dev nightly snapshot pre-release prerelease".split())
_VERSION = re.compile(r"^v?\d+(?:\.\d+)+$")


@lru_cache(maxsize=4096)
def _versions_only_prerelease(text: str, versions: tuple[str, ...], allowed: frozenset[str]) -> bool:
    """True when some requested version occurs in ``text`` only as a pre-release ("3.13.0 beta 2",
    "3.13.0 (candidate 1)"), with a qualifier the fact does not use."""
    for v in versions:
        follows = [
            (m.group(1) or "").casefold()  # a version at the end of the text has no next word
            for m in re.finditer(rf"(?<![\w.]){re.escape(v)}(?![\w.])[\s(:,-]*([A-Za-z][\w-]*)?", text)
        ]
        if follows and all(w in PRE_RELEASE and w not in allowed for w in follows):
            return True
    return False


def resolves(fv: FactView, pv: PassageView) -> bool:
    """``fact_resolved_by`` on precomputed views; same result, no re-tokenization."""
    if not fv.terms:
        return False
    if pv.has_non_answer:
        # the passage says some information is not available (REG-025): the value must come
        # from the other sentences, and they must be about the fact (>= half of its terms)
        if not pv.rest:
            return False
        if fv.lexical and len(fv.lexical & (pv.rest_stems | pv.context_stems)) / len(fv.lexical) < 0.5:
            return False
    if not all(pv.slot(check) for check in fv.slot_checks):
        return False
    if fv.quantity and not _has_quantity(fv, pv):
        return False
    if fv.agent and not _has_name(pv.rest, fv.own_tokens):
        return False
    if fv.lexical:
        # the page title and host may name the subject; the passage itself must still be about
        # the fact (at least one of its terms), and the value must come from the passage.
        # Terms count only from asserted sentences: a term that appears only in a question
        # echo or absence statement is overlap with the question, not support (REG-045).
        asserted = pv.asserted_stems
        if not fv.lexical & asserted:
            return False
        hit = len(fv.lexical & (asserted | pv.context_stems)) / len(fv.lexical)
        if hit < (1.0 if len(fv.lexical) <= 3 else 0.8):
            return False
    elif not fv.slot_checks:
        return False
    if not all(v in pv.value_tokens for v in fv.protected):
        return False
    versions = tuple(v for v in fv.protected if _VERSION.match(v))
    return not (versions and _versions_only_prerelease(pv.rest, versions, fv.own_tokens))


def fact_resolved_by(fact: str, passage: str, context: str = "") -> bool:
    return resolves(fact_view(fact), passage_view(passage, context))


def assess(
    required_facts: list[str], passages: list[str], contexts: Sequence[str] | None = None
) -> tuple[list[str], list[str]]:
    resolved: list[str] = []
    unresolved: list[str] = []
    views: list[PassageView | None] = [None] * len(passages)  # built lazily, once per passage

    def view(i: int) -> PassageView:
        v = views[i]
        if v is None:
            v = views[i] = passage_view(passages[i], contexts[i] if contexts else "")
        return v

    for fact in required_facts:
        fv = fact_view(fact)
        hit = any(resolves(fv, view(i)) for i in range(len(passages)))
        (resolved if hit else unresolved).append(fact)
    return resolved, unresolved


def addresses_objective(objective: str, text: str, context: str = "") -> bool:
    """Whether a source's selected text plausibly addresses an objective (REG-049).

    True when ``text`` plus ``context`` (title and host) contain at least half of the
    objective's distinct index terms. An objective with no index term is never addressed: then
    only the number of sources would remain, which must not establish sufficiency.
    """
    terms = set(index_terms(objective))
    if not terms:
        return False
    return 2 * len(terms & set(index_terms(f"{text} {context}"))) >= len(terms)
