"""Deterministic relevance signals beyond bag-of-words BM25 (REG-015).

* **Acronym aliases.** An objective naming a multi-word proper phrase ("Model Context Protocol")
  and a page using its initialism ("MCP") match only on the shared phrase words, so the sentence
  that answers the question ("MCP was created at Anthropic by ...") can lose to passages that
  merely repeat the phrase. The initialism is added as a query term *only when a fetched page
  actually uses it* (upper case, as a word), and an acronym in the objective is expanded with
  its definition when a page defines it ("Long Form (LF)").
* **Creator questions.** For "who created / developed / founded ... X" objectives a passage
  that states a creation relation with a named entity ("created at Anthropic by ...",
  "Anthropic introduced ...") gets an answer-type signal. When no selected passage states one,
  the engine discloses it instead of reporting COMPLETE.

No model, no external data; generic patterns only (nothing benchmark- or entity-specific).
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from dre.query.planner import content_terms

_VERB = (
    r"(?:created|invented|developed|founded|co-founded|designed|built|authored|written|wrote|"
    r"launched|introduced|started|originated|conceived|pioneered|open-sourced|released|announced)"
)
_CREATOR_Q = re.compile(
    r"^\s*(?:who|which\s+(?:company|organi[sz]ation|team|person|people|group|lab|firm|vendor))\b"
    r"[^?]*\b(?:creat|invent|develop|found|design|buil|author|wr[io]t|launch|introduc|start|"
    r"originat|conceiv|pioneer|made|make)",
    re.IGNORECASE,
)
_NAME = r"[A-Z][\w&.-]*[A-Za-z0-9](?:\s+[A-Z][\w&.-]*[A-Za-z0-9]){0,3}"
_PASSIVE = re.compile(rf"\b{_VERB}\b[^.;:\n]{{0,40}}?\b(?:by|at)\s+(?:the\s+)?({_NAME})")
_ACTIVE = re.compile(rf"\b({_NAME})\s+(?:has\s+|have\s+|had\s+|first\s+|originally\s+)?{_VERB}\b")
_NOT_NAMES = frozenset(
    "the this that these those it its we our they their he she his her you your i a an after "
    "today now then when once in on at for by with from as if since while".split()
)
_QUESTION_WORDS = frozenset(
    "who what when where which why how does do did is are was were can could should compare "
    "explain describe list find tell give".split()
)
_DEFINITION = re.compile(r"\b((?:[A-Z][a-z]+[ -]){1,5}[A-Z][a-z]+)\s+\(([A-Z]{2,7})\)")


def is_creator_question(objective: str) -> bool:
    return bool(_CREATOR_Q.search(objective))


def _initials(words: list[str]) -> str:
    return "".join(w[0] for w in words).upper()


def phrase_acronyms(objective: str) -> set[str]:
    """Initialisms of multi-word capitalised phrases in the objective ("Model Context Protocol")."""
    out: set[str] = set()
    words = re.findall(r"[A-Za-z][A-Za-z-]*", objective)
    run: list[str] = []
    for i, w in enumerate([*words, "x"]):
        if w[0].isupper() and not (i == 0 and w.casefold() in _QUESTION_WORDS):
            run.append(w)
            continue
        if len(run) >= 2:
            out.add(_initials(run))
        run = []
    return {a for a in out if 2 <= len(a) <= 7}


def alias_terms(objective: str, texts: Iterable[str]) -> list[str]:
    """Extra query terms: initialisms that pages really use, and definitions of acronyms."""
    texts = list(texts)
    extra: list[str] = []
    for acr in sorted(phrase_acronyms(objective)):
        pat = re.compile(rf"\b{acr}\b")
        if any(pat.search(t) for t in texts):
            extra.append(acr.casefold())
    for acr in sorted(set(re.findall(r"\b[A-Z]{2,7}\b", objective))):
        for t in texts:
            for long_form, short in _DEFINITION.findall(t):
                if short == acr and _initials(re.split(r"[ -]", long_form)) == acr:
                    extra.extend(content_terms(long_form))
                    break
            else:
                continue
            break
    return list(dict.fromkeys(extra))


def states_creator(passage: str, objective: str) -> bool:
    """Does the passage state who created something, naming an entity not in the question?"""
    asked = {w.casefold() for w in re.findall(r"[A-Za-z][\w-]*", objective)}
    for m in [*_PASSIVE.finditer(passage), *_ACTIVE.finditer(passage)]:
        name = m.group(1)
        first = name.split()[0].casefold()
        if first in _NOT_NAMES:
            continue
        if all(part.casefold() in asked for part in name.split()):
            continue  # the subject itself ("Model Context Protocol introduced ...")
        return True
    return False


# --------------------------------------------------------------------------- primary sources
# A page on a domain named after the subject of the question ("python.org" for Python,
# "modelcontextprotocol.io" for the Model Context Protocol, "docs.quillon.example" for Quillon)
# is the subject's own documentation, specification or announcement: a primary source. Search
# rank alone favours pages that repeat the question's words (REQ-RANK-004, HOST_PILOT finding 5).
# Generic: subject names come from the objective, never from a list of domains.
_SUBJECT_STOP = (
    _QUESTION_WORDS
    | _NOT_NAMES
    | frozenset("version release releases released latest new old official docs documentation".split())
)
_SECOND_LEVEL = frozenset("co com org net ac gov edu".split())
# Head nouns of names that denote one institution or standard as a whole (REG-026).
_WHOLE_NAME_HEADS = frozenset(
    "protocol protocols society foundation association council institute institution project "
    "language standard format specification consortium alliance union group organization "
    "organisation university college agency committee federation initiative".split()
)


def subject_names(objective: str) -> set[str]:
    """Compact lower-case names of the subjects in the objective (proper names, phrases, acronyms)."""
    names: set[str] = set()
    words = re.findall(r"[A-Za-z][A-Za-z0-9]*(?:[.-][A-Za-z0-9]+)*", objective)
    run: list[str] = []
    for i, w in enumerate([*words, ""]):
        proper = bool(w) and w[0].isupper() and w.casefold() not in _SUBJECT_STOP
        if proper and not (i == 0 and w.casefold() in _QUESTION_WORDS):
            run.append(w)
            continue
        if run:
            # a lone acronym ("HTTP", "SSRF") names a technology, not an owner with a domain:
            # live run 47599575639 treated http.dev as HTTP's primary source
            if not (len(run) == 1 and run[0].isupper()):
                names.add(re.sub(r"[^a-z0-9]", "", "".join(run).casefold()))
            # "Brand Product" names a product of the brand: the brand's own domain is first-party
            # too (REG-026: "Varnex R4" missed varnex.example). Not for acronyms or short words
            # ("HTTP Client"), and not when the run names an institution or a standard as a whole
            # ("Model Context Protocol" is not a product of "Model").
            if (
                len(run) >= 2
                and not run[0].isupper()
                and len(run[0]) >= 4
                and run[-1].casefold() not in _WHOLE_NAME_HEADS
            ):
                names.add(re.sub(r"[^a-z0-9]", "", run[0].casefold()))
            run = []
    return {n for n in names if len(n) >= 3}


def _domain_labels(host: str) -> list[str]:
    labels = [x for x in host.casefold().rstrip(".").split(".") if x]
    if len(labels) >= 3 and labels[-2] in _SECOND_LEVEL and len(labels[-1]) == 2:
        labels = labels[:-2]  # example.co.uk
    else:
        labels = labels[:-1]  # drop the top-level domain
    return [x for x in labels if x != "www"]


def names_subject(host: str, subjects: set[str]) -> bool:
    """True when a domain label is a subject's name, alone or as a hyphenated part."""
    if not subjects:
        return False
    for label in _domain_labels(host):
        parts = {label, label.replace("-", ""), *label.split("-")}
        if parts & subjects:
            return True
    return False


def about_subject(text: str, subjects: set[str], acronyms: Iterable[str] = ()) -> bool:
    """True when ``text`` (a candidate's URL, title and snippet) names one of the subjects.

    Names are compared squashed ("Harbor DB", "harbor-db", "harbordb"). A subject's acronym
    ("KMP" for "Krell Messaging Protocol") counts as a whole token only ("kmp-1-1", "KMP 1.1").
    With no subject in the objective there is nothing to compare, so every text is on-subject.
    """
    if not subjects:
        return True
    low = text.casefold()
    squashed = re.sub(r"[^a-z0-9]", "", low)
    if any(s in squashed for s in subjects):
        return True
    words = set(re.findall(r"[a-z0-9]+", low))
    return any(a.casefold() in words for a in acronyms)


# Authoritative discovery (ADR-0020): generic document-type cues, no domain list. A cue makes
# a candidate eligible for the one reserved fetch slot; it never changes a score and is no
# proof of authority.
_CUE_TITLE = re.compile(
    r"\b(RFC\s?\d{3,5}|specification|standard|official documentation|documentation|"
    r"reference manual|api reference|release notes|changelog|technical report|white paper)\b",
    re.IGNORECASE,
)
_CUE_HOST_LABELS = frozenset({"docs", "doc", "developer", "developers", "spec", "specs", "standards"})
_CUE_PATH = frozenset(
    {
        "docs",
        "doc",
        "documentation",
        "reference",
        "spec",
        "specs",
        "specification",
        "standards",
        "rfc",
        "release-notes",
        "releases",
        "changelog",
    }
)


def primary_document_cue(url: str, title: str) -> bool:
    """True when the URL or title marks a primary document type (spec, docs, release notes)."""
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    host_labels = (parts.hostname or "").casefold().split(".")
    if host_labels and host_labels[0] in _CUE_HOST_LABELS:
        return True
    segs = [x for x in parts.path.casefold().split("/") if x]
    if any(x in _CUE_PATH or re.fullmatch(r"rfc\d{3,5}(\.html|\.txt)?", x) for x in segs[:3]):
        return True
    return bool(_CUE_TITLE.search(title or ""))
