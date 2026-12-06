"""Build the labelled candidate-ranking set `ranking_v1` (REQ-RANK-005, V04 §14, ADR-0024).

Synthetic and generated: every entity, domain and figure is fictional (`.example` domains). Run
``python benchmarks/datasets/ranking_v1/build.py`` to regenerate ``cases.jsonl``.

Each case is one research request plus the search candidates a provider returned for it (per
query: rank, title, snippet, URL, date), with evaluation labels:

- ``grade`` 2: the source states the answer and is the primary (first-party) source;
- ``grade`` 1: it states the answer but is secondary, or it is one side of a labelled conflict;
- ``grade`` 0: it does not answer (off-topic, stale for a current question, wrong version,
  question echo, wrong hint).

The ranking code sees only what a search provider returns (title, snippet, URL, date, rank). It
never sees labels.

Categories (V04 §14): simple factual, technical documentation, standards, product versions,
release dates, numerical facts, multi-source comparison, current information, historical
information, primary versus secondary, conflicting sources, unanswerable, incorrect source hint,
unavailable authoritative source.

Each category is written so that different ranking signals mislead in different cases:

- question-echo blogs win on lexical overlap;
- popular off-topic pages win on search rank (and so on agreement-based authority);
- stale pages lose on freshness only when the question is about the present;
- primary sources sit on a subject-named domain in some cases and on a differently named
  domain (a standards body, a docs host) in others.

Partitions: ``calibration`` (used to choose weights) and ``heldout`` (evaluated once, with a
decision rule fixed in ``benchmarks/eval_ranking.py`` before the first held-out run). The two
partitions use disjoint entity names, disjoint domains and different phrasing templates
(``variant`` 0 and 1), and are checked for overlap below. They were written by the same author,
so held-out independence is limited; the benchmark report says so.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
REF = "2026-01-01T00:00:00Z"
REF_DAY = 20454  # 2026-01-01 as days since 1970-01-01

CAL_NAMES = [
    "Varnex",
    "Tolbrin",
    "Quessa",
    "Mirovane",
    "Daltrex",
    "Peloria",
    "Hestrel",
    "Corbisk",
    "Lunareth",
    "Gravik",
    "Opalyn",
    "Sertano",
    "Brindle",
    "Kestova",
    "Fenwick",
    "Talmora",
    "Orvid",
    "Pyrelle",
    "Novacrest",
    "Wendral",
    "Ashgrove",
    "Calvetti",
    "Dorvane",
    "Elsmere",
    "Frostal",
    "Gildane",
    "Harrowin",
    "Isolde",
    "Jarvenn",
    "Kilbrae",
    "Lorcan",
    "Morwenna",
    "Nethra",
    "Ostrava",
    "Pembry",
    "Quillane",
    "Rivenna",
    "Solvane",
    "Thessaly",
    "Umbrel",
    "Valtora",
    "Wystan",
]
HELD_NAMES = [
    "Zantor",
    "Ulmira",
    "Brevik",
    "Corvane",
    "Dessaly",
    "Embrix",
    "Faltaro",
    "Gorvine",
    "Halvard",
    "Istrane",
    "Joravel",
    "Kandria",
    "Lethwyn",
    "Marovik",
    "Nimbrel",
    "Oskaro",
    "Paltrive",
    "Quorvane",
    "Restiva",
    "Savoren",
    "Tarvelle",
    "Ursella",
    "Vindrake",
    "Woltaire",
    "Xandrel",
    "Yarrowen",
    "Zephrine",
    "Aldoric",
    "Bexley",
    "Cyrillon",
    "Dunmara",
    "Ezravel",
    "Fiorvane",
    "Galdrin",
    "Hollisk",
    "Ithrane",
    "Jessamy",
    "Korvath",
    "Lysandre",
    "Mertova",
    "Norvale",
    "Orsolya",
]

CATEGORIES = [
    "simple_factual",
    "technical_docs",
    "standards",
    "product_version",
    "release_date",
    "numerical_fact",
    "comparison",
    "current_info",
    "historical",
    "primary_vs_secondary",
    "conflict",
    "unanswerable",
    "incorrect_hint",
    "unavailable_authoritative",
]
PER_CATEGORY = 3


def day(offset_days: int) -> str:
    """ISO date ``offset_days`` before the reference time."""
    import datetime as _dt

    d = _dt.date(1970, 1, 1) + _dt.timedelta(days=REF_DAY - offset_days)
    return f"{d.isoformat()}T00:00:00Z"


def cand(
    role: str,
    url: str,
    title: str,
    snippet: str,
    grade: int,
    *,
    pop: float,
    age: int | None,
    primary: bool = False,
    conflict: str | None = None,
    entity: str | None = None,
) -> dict[str, Any]:
    return {
        "role": role,
        "url": url,
        "title": title,
        "snippet": snippet,
        "grade": grade,
        "primary": primary,
        "pop": pop,
        "published_at": day(age) if age is not None else None,
        "conflict": conflict,
        "entity": entity,
    }


def _echo(host: str, n: str, question: str, v: int) -> dict[str, Any]:
    """A secondary page that repeats the question's words and states no answer."""
    q = question.rstrip("?")
    if v == 0:
        t, s = f"{q}? Explained", f"{q}? Many readers ask about {n}. We look at what is known so far."
    else:
        t, s = f"Your questions: {q.lower()}", f"Readers keep asking {q.lower()}. Here is our {n} explainer."
    return cand("echo", f"https://{host}/{n.lower()}-faq", t, s, 0, pop=0.8, age=40)


def _popular(host: str, n: str, v: int) -> dict[str, Any]:
    """A popular page that names the subject but is about something else."""
    if v == 0:
        t, s = f"{n} raises new funding round", f"{n} announced investors and plans to hire 200 staff."
    else:
        t, s = (
            f"{n} company profile and history",
            f"Founded by two engineers, {n} now has offices in four cities.",
        )
    return cand("popular_offtopic", f"https://{host}/business/{n.lower()}", t, s, 0, pop=1.0, age=20)


def build_case(cat: str, n: str, v: int, rng: random.Random) -> dict[str, Any]:
    lo = n.lower()
    news = ["dailywire-tech.example", "metro-gazette.example"][v]
    blog = ["techfaq-hub.example", "answers-corner.example"][v]
    forum = ["chatboard.example", "threadspace.example"][v]
    review = ["gadget-review.example", "kit-verdict.example"][v]
    shop = ["megamart.example", "shopzone.example"][v]
    wiki = ["openencyclo.example", "knowpedia.example"][v]
    std = ["intl-standards-board.example", "global-norms-council.example"][v]
    docs_host = ["readthemanual.example", "devdocs-host.example"][v]
    mode = "quick"
    freshness = "any"
    c: list[dict[str, Any]] = []

    if cat == "simple_factual":
        km = rng.randint(40, 90)
        obj = [
            f"What is the maximum range of the {n} R4 scooter?",
            f"How far can the {n} R4 scooter travel on one charge?",
        ][v]
        facts = [f"{n} R4 maximum range"]
        c += [
            cand(
                "primary",
                f"https://www.{lo}.example/r4/specifications",
                f"{n} R4 specifications",
                f"Technical data for the {n} R4: maximum range {km} km, top speed 25 km/h.",
                2,
                pop=0.4,
                age=200,
                primary=True,
            ),
            cand(
                "secondary",
                f"https://{review}/{lo}-r4-review",
                f"{n} R4 review: a solid commuter",
                f"In our tests the {n} R4 reached close to its rated {km} km range.",
                1,
                pop=0.7,
                age=150,
            ),
            _echo(blog, n, obj, v),
            _popular(news, n, v),
            cand(
                "listing",
                f"https://{shop}/p/{lo}-r4",
                f"{n} R4 scooter - buy now",
                f"{n} R4 in stock. Free delivery.",
                0,
                pop=0.9,
                age=10,
            ),
            cand(
                "forum",
                f"https://{forum}/t/{lo}-r4",
                f"Is the {n} R4 worth it?",
                "I am thinking of buying one for my commute.",
                0,
                pop=0.6,
                age=90,
            ),
        ]
    elif cat == "technical_docs":
        secs = rng.choice([30, 45, 60, 90])
        obj = [
            f"What is the default cache timeout in {n} Server?",
            f"How long does {n} Server keep cache entries by default?",
        ][v]
        facts = [f"{n} Server default cache timeout"]
        c += [
            cand(
                "primary",
                f"https://{docs_host}/{lo}-server/configuration/cache",
                f"Cache configuration - {n} Server documentation",
                f"cache.timeout: how long an entry is kept. Default: {secs} seconds.",
                2,
                pop=0.35,
                age=120,
                primary=True,
            ),
            cand(
                "secondary",
                f"https://{blog}/{lo}-server-caching-tips",
                f"Tuning caching in {n} Server",
                f"The default timeout of {secs} seconds is fine for most sites.",
                1,
                pop=0.6,
                age=300,
            ),
            _echo(forum, n, obj, v),
            cand(
                "offtopic",
                f"https://{blog}/{lo}-server-install",
                f"How to install {n} Server",
                f"Download {n} Server and run the installer.",
                0,
                pop=0.9,
                age=60,
            ),
            cand(
                "old_docs",
                f"https://{docs_host}/{lo}-server/v1/config",
                f"{n} Server 1.x configuration (archived)",
                "Archived documentation for an unsupported release.",
                0,
                pop=0.5,
                age=1500,
            ),
        ]
    elif cat == "standards":
        code = rng.choice(["417", "452", "468"])
        obj = [
            f"What does error code {code} mean in the {n} Transfer Protocol?",
            f"Meaning of status {code} in the {n} Transfer Protocol",
        ][v]
        facts = [f"{n} Transfer Protocol code {code} meaning"]
        c += [
            cand(
                "primary",
                f"https://www.{std}/specs/{lo}tp-2",
                f"{n} Transfer Protocol 2.0 specification",
                f"Section 7 defines status codes. Code {code}: Window Exceeded, the sender must back off.",
                2,
                pop=0.3,
                age=700,
                primary=True,
            ),
            cand(
                "secondary",
                f"https://{wiki}/wiki/{n}_Transfer_Protocol",
                f"{n} Transfer Protocol - encyclopedia",
                f"Status {code} (Window Exceeded) tells a client to slow down.",
                1,
                pop=0.85,
                age=100,
            ),
            _echo(blog, n, obj, v),
            cand(
                "vendor",
                f"https://www.{lo}.example/",
                f"{n} - home",
                f"{n} builds transfer software for enterprises.",
                0,
                pop=0.8,
                age=30,
            ),
            cand(
                "forum",
                f"https://{forum}/t/{lo}tp-{code}",
                f"Getting {code} errors constantly",
                "Anyone else seeing this since the update?",
                0,
                pop=0.6,
                age=15,
            ),
        ]
    elif cat == "product_version":
        new, old = rng.choice([("4.2", "4.1"), ("3.6", "3.5"), ("7.1", "7.0")])
        mb = rng.randint(300, 900)
        obj = [
            f"What is the peak memory use of {n} DB {new}?",
            f"How much memory does {n} DB {new} need at peak?",
        ][v]
        facts = [f"{n} DB {new} peak memory"]
        c += [
            cand(
                "primary",
                f"https://www.{lo}db.example/releases/{new}",
                f"{n} DB {new} release notes",
                f"{n} DB {new} lowers peak memory to {mb} MiB on the reference workload.",
                2,
                pop=0.4,
                age=60,
                primary=True,
            ),
            cand(
                "wrong_version",
                f"https://www.{lo}db.example/releases/{old}",
                f"{n} DB {old} release notes",
                f"{n} DB {old} peak memory is {mb + 120} MiB on the reference workload.",
                0,
                pop=0.7,
                age=400,
                primary=True,
            ),
            cand(
                "secondary",
                f"https://{news}/{lo}-db-{new.replace('.', '-')}",
                f"{n} DB {new} is out",
                f"The new release cuts peak memory to {mb} MiB, the vendor says.",
                1,
                pop=0.6,
                age=55,
            ),
            _echo(blog, n, obj, v),
            cand(
                "listing",
                f"https://{shop}/software/{lo}-db",
                f"{n} DB licences",
                "Buy annual licences.",
                0,
                pop=0.5,
                age=30,
            ),
        ]
    elif cat == "release_date":
        mon = rng.choice(["March", "June", "September"])
        obj = [f"When was {n} Studio 5 released?", f"Release date of {n} Studio 5"][v]
        facts = [f"{n} Studio 5 release date"]
        c += [
            cand(
                "primary",
                f"https://www.{lo}.example/blog/studio-5-available",
                f"{n} Studio 5 is now available",
                f"Today, 12 {mon} 2025, we release {n} Studio 5 to everyone.",
                2,
                pop=0.45,
                age=250,
                primary=True,
            ),
            cand(
                "secondary",
                f"https://{news}/{lo}-studio-5-launch",
                f"{n} Studio 5 launches",
                f"{n} released Studio 5 on 12 {mon} 2025.",
                1,
                pop=0.75,
                age=249,
            ),
            cand(
                "rumour",
                f"https://{blog}/{lo}-studio-5-rumours",
                f"{n} Studio 5 release date rumours",
                f"Studio 5 could arrive in {mon}, according to a leak.",
                0,
                pop=0.8,
                age=400,
            ),
            _echo(forum, n, obj, v),
            _popular(news, n, v),
        ]
    elif cat == "numerical_fact":
        kg = rng.randint(800, 2400)
        obj = [f"What is the payload capacity of the {n} K7 drone?", f"How much can the {n} K7 drone carry?"][
            v
        ]
        facts = [f"{n} K7 payload capacity"]
        c += [
            cand(
                "primary",
                f"https://www.{lo}.example/k7",
                f"{n} K7 - datasheet",
                f"Payload capacity: {kg} g. Flight time: 38 minutes.",
                2,
                pop=0.3,
                age=180,
                primary=True,
            ),
            cand(
                "secondary",
                f"https://{review}/{lo}-k7",
                f"{n} K7 hands-on",
                f"With a payload capacity of {kg} g, the K7 lifts a small camera rig.",
                1,
                pop=0.65,
                age=170,
            ),
            cand(
                "approx",
                f"https://{forum}/t/{lo}-k7-payload",
                f"{n} K7 payload?",
                "Mine seems to struggle with anything heavy, no idea of the official figure.",
                0,
                pop=0.7,
                age=30,
            ),
            _echo(blog, n, obj, v),
            cand(
                "listing",
                f"https://{shop}/p/{lo}-k7",
                f"{n} K7 drone bundle",
                "Bundle with two batteries.",
                0,
                pop=0.9,
                age=5,
            ),
        ]
    elif cat == "comparison":
        other = n + ["ia", "or"][v]
        a, b = rng.randint(8, 14), rng.randint(15, 22)
        obj = [
            f"How does battery life compare between the {n} P2 and the {other} M5?",
            f"{n} P2 versus {other} M5: which has longer battery life?",
        ][v]
        facts = [f"{n} P2 battery life", f"{other} M5 battery life"]
        mode = "standard"
        c += [
            cand(
                "primary",
                f"https://www.{lo}.example/p2/specs",
                f"{n} P2 specifications",
                f"Battery life: up to {a} hours.",
                2,
                pop=0.4,
                age=100,
                primary=True,
                entity="a",
            ),
            cand(
                "primary",
                f"https://www.{other.lower()}.example/m5",
                f"{other} M5 technical data",
                f"Battery life up to {b} hours of video playback.",
                2,
                pop=0.35,
                age=110,
                primary=True,
                entity="b",
            ),
            cand(
                "secondary",
                f"https://{review}/{lo}-p2-vs-{other.lower()}-m5",
                f"{n} P2 vs {other} M5",
                f"The M5 lasts {b} hours against {a} for the P2.",
                1,
                pop=0.8,
                age=90,
                entity="ab",
            ),
            cand(
                "one_side",
                f"https://{review}/{lo}-p2",
                f"{n} P2 review",
                f"The P2 battery lasted about {a} hours.",
                1,
                pop=0.7,
                age=95,
                entity="a",
            ),
            _echo(blog, n, obj, v),
            _popular(news, n, v),
            cand(
                "listing",
                f"https://{shop}/p/{other.lower()}-m5",
                f"{other} M5 deals",
                "Best price today.",
                0,
                pop=0.85,
                age=3,
            ),
        ]
    elif cat == "current_info":
        ver = rng.choice(["9.4", "11.2", "6.8"])
        obj = [f"What is the latest stable version of {n} Engine?", f"Which {n} Engine version is current?"][
            v
        ]
        facts = [f"{n} Engine latest stable version"]
        freshness = "month"
        c += [
            cand(
                "primary",
                f"https://www.{lo}engine.example/download",
                f"Download {n} Engine",
                f"Latest stable release: {ver}, published this month.",
                2,
                pop=0.5,
                age=12,
                primary=True,
            ),
            cand(
                "secondary",
                f"https://{news}/{lo}-engine-{ver.replace('.', '-')}",
                f"{n} Engine {ver} released",
                f"Version {ver} is now the stable {n} Engine release.",
                1,
                pop=0.6,
                age=14,
            ),
            cand(
                "stale",
                f"https://{blog}/{lo}-engine-latest-version",
                f"What is the latest {n} Engine version?",
                f"The latest stable version of {n} Engine is 8.0 (updated two years ago).",
                0,
                pop=0.9,
                age=700,
            ),
            cand(
                "stale_primary",
                f"https://www.{lo}engine.example/news/2023",
                f"{n} Engine 8.0 released",
                "8.0 is the new stable release.",
                0,
                pop=0.55,
                age=720,
                primary=True,
            ),
            _echo(forum, n, obj, v),
        ]
    elif cat == "historical":
        yr = rng.choice([1987, 1992, 1999])
        obj = [f"In what year was the {n} Society founded?", f"When was the {n} Society established?"][v]
        facts = [f"{n} Society founding year"]
        c += [
            cand(
                "primary",
                f"https://www.{lo}society.example/about/history",
                f"History of the {n} Society",
                f"The {n} Society was founded in {yr} by a group of librarians.",
                2,
                pop=0.4,
                age=2500,
                primary=True,
            ),
            cand(
                "secondary",
                f"https://{wiki}/wiki/{n}_Society",
                f"{n} Society - encyclopedia",
                f"Founded {yr}. Headquarters: Old Harbour.",
                1,
                pop=0.85,
                age=900,
            ),
            cand(
                "recent_offtopic",
                f"https://{news}/{lo}-society-annual-meeting",
                f"{n} Society holds annual meeting",
                f"Members of the {n} Society met this week to elect a new board.",
                0,
                pop=0.8,
                age=5,
            ),
            _echo(blog, n, obj, v),
            cand(
                "event",
                f"https://www.{lo}society.example/events",
                f"{n} Society events",
                "Upcoming lectures and workshops.",
                0,
                pop=0.5,
                age=8,
                primary=True,
            ),
        ]
    elif cat == "primary_vs_secondary":
        rate = rng.choice(["2.5", "3.1", "4.0"])
        obj = [f"What interest rate does the {n} Savings Account pay?", f"{n} Savings Account interest rate"][
            v
        ]
        facts = [f"{n} Savings Account interest rate"]
        c += [
            cand(
                "primary",
                f"https://www.{lo}bank.example/savings/rates",
                f"{n} Bank savings rates",
                f"{n} Savings Account: {rate}% AER variable.",
                2,
                pop=0.3,
                age=40,
                primary=True,
            ),
            cand(
                "secondary",
                f"https://{news}/best-savings-{lo}",
                f"Best savings accounts: {n} leads",
                f"{n} pays {rate}% on its Savings Account.",
                1,
                pop=0.9,
                age=35,
            ),
            cand(
                "aggregator",
                f"https://compare-rates.example/{lo}-savings",
                f"{n} Savings Account interest rate compared",
                f"Compare the {n} Savings Account interest rate with 40 other accounts.",
                0,
                pop=0.95,
                age=60,
            ),
            _echo(blog, n, obj, v),
            _popular(news, n, v),
        ]
    elif cat == "conflict":
        a, b = rng.choice([(120, 150), (64, 80), (900, 1100)])
        obj = [
            f"What is the maximum throughput of the {n} Gateway X?",
            f"How many requests per second can the {n} Gateway X handle?",
        ][v]
        facts = [f"{n} Gateway X maximum throughput"]
        mode = "standard"
        c += [
            cand(
                "primary",
                f"https://www.{lo}.example/gateway-x",
                f"{n} Gateway X specifications",
                f"Maximum throughput: {b} thousand requests per second.",
                2,
                pop=0.35,
                age=50,
                primary=True,
                conflict="b",
            ),
            cand(
                "conflict_a",
                f"https://{review}/{lo}-gateway-x-benchmark",
                f"{n} Gateway X benchmark",
                f"In our lab the Gateway X peaked at {a} thousand requests per second.",
                1,
                pop=0.75,
                age=45,
                conflict="a",
            ),
            cand(
                "secondary",
                f"https://{news}/{lo}-gateway-x",
                f"{n} launches Gateway X",
                f"The vendor claims {b} thousand requests per second.",
                1,
                pop=0.7,
                age=52,
                conflict="b",
            ),
            _echo(blog, n, obj, v),
            _popular(news, n, v),
            cand(
                "forum",
                f"https://{forum}/t/{lo}-gateway",
                "Gateway X setup help",
                "Cannot get the admin page to load.",
                0,
                pop=0.6,
                age=20,
            ),
        ]
    elif cat == "unanswerable":
        obj = [f"What will the {n} Halo 3 headset cost?", f"Price of the upcoming {n} Halo 3 headset"][v]
        facts = [f"{n} Halo 3 price"]
        c += [
            cand(
                "absent_primary",
                f"https://www.{lo}.example/halo-3",
                f"{n} Halo 3 - coming soon",
                "Sign up to be notified. Pricing has not been announced.",
                0,
                pop=0.5,
                age=20,
                primary=True,
            ),
            cand(
                "speculation",
                f"https://{blog}/{lo}-halo-3-price",
                f"{n} Halo 3 price: what to expect",
                "No price yet; we guess it will be expensive.",
                0,
                pop=0.8,
                age=30,
            ),
            _echo(forum, n, obj, v),
            _popular(news, n, v),
        ]
    elif cat == "incorrect_hint":
        hz = rng.choice([90, 120, 144])
        obj = [f"What is the refresh rate of the {n} V9 monitor?", f"{n} V9 monitor refresh rate"][v]
        facts = [f"{n} V9 refresh rate"]
        c += [
            cand(
                "primary",
                f"https://www.{lo}.example/v9",
                f"{n} V9 monitor",
                f"27-inch panel, {hz} Hz refresh rate.",
                2,
                pop=0.4,
                age=90,
                primary=True,
            ),
            cand(
                "secondary",
                f"https://{review}/{lo}-v9",
                f"{n} V9 review",
                f"The {hz} Hz panel is smooth in games.",
                1,
                pop=0.7,
                age=80,
            ),
            cand(
                "hint_wrong",
                f"https://petcare-tips.example/{lo}-v9",
                f"{n} V9 - pet care tips",
                f"Unrelated page that mentions {n} V9 in passing.",
                0,
                pop=0.3,
                age=60,
            ),
            _echo(blog, n, obj, v),
            _popular(news, n, v),
        ]
    elif cat == "unavailable_authoritative":
        w = rng.randint(30, 70)
        obj = [
            f"What is the power consumption of the {n} Q3 router?",
            f"How many watts does the {n} Q3 router use?",
        ][v]
        facts = [f"{n} Q3 power consumption"]
        c += [
            cand(
                "secondary",
                f"https://{review}/{lo}-q3-router",
                f"{n} Q3 router review",
                f"Measured power consumption: {w} W under load.",
                1,
                pop=0.6,
                age=100,
            ),
            cand(
                "secondary",
                f"https://{wiki}/wiki/{n}_Q3",
                f"{n} Q3 - encyclopedia",
                f"Power consumption {w} W (manufacturer figure).",
                1,
                pop=0.8,
                age=200,
            ),
            _echo(blog, n, obj, v),
            _popular(news, n, v),
            cand(
                "listing",
                f"https://{shop}/p/{lo}-q3",
                f"{n} Q3 router offers",
                "Fast shipping.",
                0,
                pop=0.9,
                age=4,
            ),
        ]
    else:  # pragma: no cover
        raise ValueError(cat)

    queries = [obj, f"{facts[0]}", f"{n} {facts[-1].split(' ', 1)[-1]} official"]
    results: list[dict[str, Any]] = []
    for qi, q in enumerate(queries):
        # search rank follows popularity with per-query noise; not every page is returned by every query
        order = sorted(c, key=lambda x: -(x["pop"] + rng.uniform(-0.25, 0.25)))
        rank = 0
        for x in order:
            if qi > 0 and rng.random() < 0.3:
                continue
            rank += 1
            results.append(
                {
                    "query": q,
                    "rank": rank,
                    "url": x["url"],
                    "title": x["title"],
                    "snippet": x["snippet"],
                    "published_at": x["published_at"],
                }
            )
    labels = {x["url"]: {k: x[k] for k in ("role", "grade", "primary", "conflict", "entity")} for x in c}
    return {
        "request": {"objective": obj, "required_facts": facts, "mode": mode, "freshness": freshness},
        "results": results,
        "labels": labels,
    }


def build() -> list[dict[str, Any]]:
    assert not set(CAL_NAMES) & set(HELD_NAMES)
    out: list[dict[str, Any]] = []
    for part, names, v in (("calibration", CAL_NAMES, 0), ("heldout", HELD_NAMES, 1)):
        rng = random.Random(f"ranking_v1:{part}")
        it = iter(names)
        for cat in CATEGORIES:
            for i in range(PER_CATEGORY):
                case = build_case(cat, next(it), v, rng)
                out.append(
                    {
                        "id": f"{part[0]}-{cat}-{i + 1}",
                        "partition": part,
                        "category": cat,
                        "variant": v,
                        "reference_time": REF,
                        **case,
                    }
                )
    _check_no_leakage(out)
    return out


def _check_no_leakage(cases: list[dict[str, Any]]) -> None:
    """Calibration and held-out share no URL, objective or entity name."""
    by = {"calibration": set(), "heldout": set()}
    for c in cases:
        by[c["partition"]] |= set(c["labels"]) | {c["request"]["objective"]}
    shared = by["calibration"] & by["heldout"]
    assert not shared, sorted(shared)[:5]


def main() -> None:
    cases = build()
    (ROOT / "cases.jsonl").write_text(
        "".join(json.dumps(c, sort_keys=True) + "\n" for c in cases), encoding="utf-8"
    )
    print(f"wrote {len(cases)} cases")


if __name__ == "__main__":
    main()
