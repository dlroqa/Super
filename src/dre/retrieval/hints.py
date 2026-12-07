"""Source hints: experimental, benchmark-only (ADR-0016, ADR-0020; V04 §8–§12).

**Not part of the public contract.** No transport passes hints. Only benchmarks and tests use
them, through the keyword-only ``experimental_hints`` argument of ``ResearchEngine.research``.
The ``dre_web_research`` input schema is unchanged.

A hint is an *untrusted candidate*, never proof of relevance or authority (V04 §11):

- Hints are validated syntactically here, with the same ``validate_url`` policy that page
  fetches use (scheme, port, credentials, IP literals, local names). Hinted fetches then go
  through the ordinary guarded fetcher, so DNS and connect-time checks, rebinding protection,
  redirect revalidation, size, content-type and decompression limits all apply unchanged.
- Hints never change configuration, budgets, cache scope or provider policy. A hinted fetch is
  charged to the request's ordinary page-fetch budget. A hint is never a trusted endpoint.
- Rejected hints become explicit limitations; the request continues with ordinary discovery.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from dre.ranking.scoring import canonical_url
from dre.security.ssrf import BlockedDestinationError, NetworkPolicy, _parse_ip_literal, validate_url

MAX_HINTS = 3  # URLs and domains together (ADR-0016)
MAX_URL_CHARS = 512
MAX_DOMAIN_CHARS = 253
_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")


@dataclass(frozen=True)
class SourceHints:
    """Raw caller-supplied hints. Validation happens in :func:`validate_hints`."""

    urls: tuple[str, ...] = ()
    domains: tuple[str, ...] = ()


@dataclass
class ValidatedHints:
    urls: list[str] = field(default_factory=list)  # canonical URLs, deduplicated, input order
    domains: list[str] = field(default_factory=list)  # lower-case registrable hosts
    rejected: list[tuple[str, str]] = field(default_factory=list)  # (kind, reason); no values

    @property
    def empty(self) -> bool:
        return not self.urls and not self.domains

    def on_hinted_domain(self, host: str) -> bool:
        host = host.casefold().rstrip(".")
        return any(host == d or host.endswith("." + d) for d in self.domains)


def _clean_domain(raw: str) -> str:
    d = raw.strip().casefold().rstrip(".")
    if not d or len(d) > MAX_DOMAIN_CHARS:
        raise BlockedDestinationError("domain length")
    if any(c in d for c in "/:@?#%\\ ") or d.startswith("*"):
        raise BlockedDestinationError("domain must be a bare host name")
    try:
        d = d.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise BlockedDestinationError("domain not IDNA-encodable") from exc
    if _parse_ip_literal(d) is not None:
        raise BlockedDestinationError("ip literal not allowed as a domain hint")
    labels = d.split(".")
    if len(labels) < 2 or not all(_LABEL.match(x) for x in labels) or labels[-1].isdigit():
        raise BlockedDestinationError("not a registrable host name")
    if d in {"localhost", "localhost.localdomain"} or d.endswith((".localhost", ".local", ".internal")):
        raise BlockedDestinationError("local hostname")
    return d


def validate_hints(hints: SourceHints | None, policy: NetworkPolicy) -> ValidatedHints:
    """Validate and normalize hints. Never raises; rejected entries are reported by reason only."""
    out = ValidatedHints()
    if hints is None:
        return out
    entries: Iterable[tuple[str, str]] = [("url", u) for u in hints.urls] + [
        ("domain", d) for d in hints.domains
    ]
    seen: set[str] = set()
    for i, (kind, raw) in enumerate(entries):
        if i >= MAX_HINTS:
            out.rejected.append((kind, "too many hints"))
            continue
        if not isinstance(raw, str):
            out.rejected.append((kind, "not a string"))
            continue
        try:
            if kind == "url":
                if len(raw) > MAX_URL_CHARS:
                    raise BlockedDestinationError("url too long")
                if urlsplit(raw.strip()).scheme.casefold() != "https":
                    raise BlockedDestinationError("hinted urls must use https")
                validate_url(raw.strip(), policy)
                cu = canonical_url(raw)
                if cu not in seen:
                    seen.add(cu)
                    out.urls.append(cu)
            else:
                d = _clean_domain(raw)
                if d not in out.domains:
                    out.domains.append(d)
        except (BlockedDestinationError, ValueError) as exc:
            out.rejected.append((kind, str(exc) or "invalid"))
    return out
