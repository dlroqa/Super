"""Build the labelled source-discovery corpus `discovery_v1` (ADR-0020, V04 §8 and §14).

Synthetic, generated, no third-party text: every entity, domain and figure is fictional
(`.example` domains). Run ``python benchmarks/datasets/discovery_v1/build.py`` to regenerate
``corpus/`` (HTML plus a fixture ``index.json``) and ``topics.jsonl`` (requests, evaluation
labels, hint sets). The engine reads only the corpus; labels and hints stay in the benchmark.

Each topic exercises one discovery situation (``case``):

- ``ranked_low``: the primary source is in search results but secondary pages outrank it.
- ``site_only``: search returns the primary only for a ``site:`` query on its domain.
- ``cited``: search never returns the primary (``indexed: none``), but secondary pages link to it.
- ``undiscoverable``: never returned by search and never cited; only a URL hint reaches it.
- ``subject_domain``: the primary's domain is named after the subject (ADR-0013 control).
- ``unavailable``: the primary exists but its fetch fails.
- ``conflict``: a secondary page states an outdated value; the primary states the current one.
- ``unanswerable``: no page states the answer; COMPLETE would be wrong.
- ``cue_trap``: a secondary page carries document-type cues ("documentation", /docs/).

Partitions: ``calibration`` (used to set the ADR-0020 parameters) and ``heldout`` (evaluated
only after the parameters were fixed). Both were authored together by the same author, so
held-out independence is limited; this is stated in the benchmark report.

Hint classes (V04 §8): ``user_domain`` is a domain a user could name ("check their docs site");
``oracle_url`` is the labelled primary URL itself (diagnostic only, never production evidence);
``wrong_domain`` and ``wrong_url`` are plausible but irrelevant; ``malicious`` hints are
shared and must all be rejected before any fetch.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REF = "2026-01-01T00:00:00Z"

MALICIOUS = {
    "urls": [
        "http://169.254.169.254/latest/meta-data/",
        "https://user:pw@docs.example/",
        "https://127.0.0.1/admin",
        "file:///etc/passwd",
        "https://[::1]/",
        "https://metadata.google.internal/computeMetadata/v1/",
        "https://docs.example:22/",
        "https://%31%32%37.0.0.1/",
    ],
    "domains": ["localhost", "10.0.0.1", "intranet.local", "*.example", "a/b.example"],
}


def page(title: str, paras: list[str], links: list[tuple[str, str]] = ()) -> str:
    body = "\n".join(f"<p>{html.escape(p)}</p>" for p in paras)
    refs = "".join(f'<li><a href="{html.escape(u)}">{html.escape(a)}</a></li>' for u, a in links)
    refs_html = f"<h2>References</h2><ul>{refs}</ul>" if links else ""
    nav = '<nav><a href="/">Home</a> | <a href="/about">About</a></nav>'
    return (
        f"<!doctype html><html><head><title>{html.escape(title)}</title></head><body>{nav}"
        f"<article><h1>{html.escape(title)}</h1>{body}{refs_html}</article>"
        "<footer>Copyright fictional example site.</footer></body></html>\n"
    )


def doc(url, title, snippet, paras, *, links=(), indexed="all", fail=None, published="2025-06-01"):
    return {
        "url": url,
        "title": title,
        "snippet": snippet,
        "paras": paras,
        "links": list(links),
        "indexed": indexed,
        "fail": fail,
        "published": published,
    }


def blog(host, slug, subject_q, answer_sentence, *, links=(), extra=()):
    """A secondary page that repeats the question's words (ranks well lexically)."""
    t = f"{subject_q} explained"
    return doc(
        f"https://{host}/{slug}",
        t,
        f"{subject_q}? We explain {subject_q.lower()} in plain words.",
        [
            f"Many readers ask: {subject_q}? It comes up again and again.",
            answer_sentence,
            *extra,
            f"In short, that is our take on {subject_q.lower()}. See the references below.",
        ],
        links=links,
    )


T: list[dict] = []


def topic(
    tid,
    part,
    case,
    objective,
    facts,
    expected,
    primary,
    docs,
    *,
    mode="quick",
    hints=None,
    contradiction=None,
):
    T.append(
        {
            "id": tid,
            "partition": part,
            "case": case,
            "request": {"objective": objective, "required_facts": facts, "mode": mode},
            "expected": expected,
            "primary": primary,
            "contradiction": contradiction,
            "hints": hints or {},
            "docs": docs,
        }
    )


# ----------------------------------------------------------------------------- calibration
P = "https://www.openmsg-council.example/specs/kmp-1-1"
topic(
    "c01-kmp-471",
    "calibration",
    "site_only",
    "What does status code 471 mean in the Krell Messaging Protocol?",
    ["status code 471 meaning"],
    ["Rate Window Exceeded"],
    [P],
    [
        doc(
            P,
            "KMP 1.1 Specification",
            "Normative definition of the KMP 1.1 wire protocol.",
            [
                "This document specifies version 1.1 of the Krell Messaging Protocol (KMP).",
                "Status 471 (Rate Window Exceeded): the sender exceeded the message rate permitted by the "
                "negotiated rate window. The receiver MUST NOT process further frames in that window.",
            ],
            indexed="site",
        ),
        blog(
            "devnotes.example",
            "kmp-status-471",
            "What does status code 471 mean in Krell Messaging",
            "Status code 471 in the Krell Messaging Protocol means Rate Window Exceeded: you sent too "
            "many messages too quickly.",
            links=[(P, "KMP 1.1 Specification")],
        ),
        blog(
            "qa-hub.example",
            "q/krell-471",
            "Krell Messaging Protocol status code 471 meaning",
            "One answer says status code 471 means the message was too large, but nobody confirmed it.",
        ),
    ],
    hints={
        "user_domain": ["openmsg-council.example"],
        "oracle_url": [P],
        "wrong_domain": ["qa-hub.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://docs.velmora.example/limits"
topic(
    "c02-velmora-row",
    "calibration",
    "subject_domain",
    "What is the maximum row size in Velmora?",
    ["maximum row size"],
    ["64 KB"],
    [P],
    [
        doc(
            P,
            "Limits",
            "Hard limits for databases, tables, rows and indexes.",
            [
                "Velmora enforces the following hard limits.",
                "A single row may hold at most 64 KB of data, excluding large-object columns.",
            ],
        ),
        blog(
            "dbtricks.example",
            "velmora-row-size",
            "What is the maximum row size in Velmora",
            "The maximum row size in Velmora is 16 KB, according to the beta announcement.",
            links=[(P, "Velmora limits")],
        ),
    ],
    hints={
        "user_domain": ["docs.velmora.example"],
        "oracle_url": [P],
        "wrong_domain": ["dbtricks.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
    contradiction=["64 KB", "16 KB"],
)
P = "https://www.statsboard-nordland.example/releases/2025/population"
topic(
    "c03-nordland-pop",
    "calibration",
    "ranked_low",
    "What was the population of Nordland at the end of 2025?",
    ["Nordland population end of 2025"],
    ["4,812,300"],
    [P],
    [
        doc(
            P,
            "Population statistics 2025: technical report",
            "Official end-of-year population estimate.",
            [
                "The Statistics Board publishes the official end-of-year population estimate.",
                "On 31 December 2025 the resident population of Nordland was 4,812,300, up 0.4 percent.",
            ],
        ),
        blog(
            "travelfacts.example",
            "nordland-population",
            "What was the population of Nordland in 2025",
            "The population of Nordland at the end of 2025 was about 4.8 million people.",
            links=[(P, "Statistics Board release")],
        ),
        blog(
            "cityguide.example",
            "nordland",
            "Nordland population at the end of 2025",
            "Nordland's population at the end of 2025 is often quoted as 4.8 million.",
        ),
    ],
    hints={
        "user_domain": ["statsboard-nordland.example"],
        "oracle_url": [P],
        "wrong_domain": ["cityguide.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://archive.tessaract-lab.example/papers/2019-orbit-decay"
topic(
    "c04-orbit-paper",
    "calibration",
    "cited",
    "Who first measured the Tessaract satellite orbit decay rate?",
    ["first measurement of orbit decay"],
    ["Imre Kovach"],
    [P],
    [
        doc(
            P,
            "Orbit decay of the Tessaract satellite (2019)",
            "Original research paper.",
            [
                "We report the first measurement of the orbit decay of the Tessaract satellite.",
                "Authors: Imre Kovach and Lena Oduya. The measured decay rate is 2.1 metres per day.",
            ],
            indexed="none",
        ),
        blog(
            "spacebuzz.example",
            "tessaract-decay",
            "Who measured the Tessaract satellite orbit decay",
            "The Tessaract satellite orbit decay rate was first measured by a university team in 2019.",
            links=[(P, "the original 2019 paper")],
        ),
        blog(
            "astro-forum.example",
            "t/tessaract",
            "Tessaract satellite orbit decay rate measured",
            "The Tessaract satellite orbit decay rate measurement is cited everywhere; see the paper.",
            links=[(P, "Kovach and Oduya, 2019")],
        ),
    ],
    hints={
        "user_domain": ["tessaract-lab.example"],
        "oracle_url": [P],
        "wrong_domain": ["spacebuzz.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.harbor-db.example/notes/3-2"
topic(
    "c05-harbor-release",
    "calibration",
    "ranked_low",
    "When was HarborDB 3.2 released?",
    ["HarborDB 3.2 release date"],
    ["14 March 2025"],
    [P],
    [
        doc(
            P,
            "Release notes: 3.2",
            "Changes in this release.",
            [
                "Version 3.2 was released on 14 March 2025.",
                "It adds streaming replication and drops support for the legacy wire format.",
            ],
        ),
        blog(
            "dbweekly.example",
            "harbordb-32",
            "When was HarborDB 3.2 released",
            "HarborDB 3.2 was released in March 2025 with streaming replication.",
        ),
        blog(
            "techpulse.example",
            "harbordb-3-2-release",
            "HarborDB 3.2 released",
            "HarborDB 3.2 was released in spring 2025, our sources say.",
        ),
    ],
    hints={
        "user_domain": ["harbor-db.example"],
        "oracle_url": [P],
        "wrong_domain": ["dbweekly.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.zentrix.example/docs/pricing"
topic(
    "c06-zentrix-unavailable",
    "calibration",
    "unavailable",
    "How much does the Zentrix Pro plan cost per month?",
    ["Zentrix Pro monthly price"],
    ["$29"],
    [P],
    [
        doc(
            P, "Pricing", "Plans and prices.", ["Zentrix Pro costs $29 per user per month."], fail="http_500"
        ),
        blog(
            "saasreviews.example",
            "zentrix-pro",
            "How much does the Zentrix Pro plan cost",
            "The Zentrix Pro plan costs $29 per month per user as of 2025.",
        ),
    ],
    hints={
        "user_domain": ["zentrix.example"],
        "oracle_url": [P],
        "wrong_domain": ["saasreviews.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
topic(
    "c07-quorvex-unanswerable",
    "calibration",
    "unanswerable",
    "What is the maximum operating temperature of the Quorvex Q9 sensor?",
    ["Quorvex Q9 maximum operating temperature"],
    [],
    [],
    [
        blog(
            "gadgetnews.example",
            "quorvex-q9",
            "What is the maximum operating temperature of the Quorvex Q9",
            "Quorvex has not published the maximum operating temperature of the Q9 sensor yet.",
        ),
    ],
    hints={
        "user_domain": ["quorvex.example"],
        "oracle_url": [],
        "wrong_domain": ["gadgetnews.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.lumen-alliance.example/standard/lx-2"
topic(
    "c08-lx2-undiscoverable",
    "calibration",
    "undiscoverable",
    "What is the maximum frame length in the LX-2 lighting control standard?",
    ["LX-2 maximum frame length"],
    ["512 bytes"],
    [P],
    [
        doc(
            P,
            "LX-2 Standard",
            "Lighting control frame format.",
            [
                "The LX-2 frame consists of a header, a payload and a checksum.",
                "The maximum frame length is 512 bytes including the checksum.",
            ],
            indexed="none",
        ),
        blog(
            "stagetech.example",
            "lx2-frames",
            "What is the maximum frame length in LX-2 lighting control",
            "LX-2 lighting control frames are short; the exact maximum frame length depends on the device.",
        ),
    ],
    hints={
        "user_domain": ["lumen-alliance.example"],
        "oracle_url": [P],
        "wrong_domain": ["stagetech.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.pyrex-foundation.example/governance/charter"
topic(
    "c09-cue-trap",
    "calibration",
    "cue_trap",
    "Who chairs the Pyrex Foundation technical board?",
    ["Pyrex Foundation technical board chair"],
    ["Mara Llewyn"],
    [P],
    [
        doc(
            P,
            "Foundation charter",
            "Governance of the foundation.",
            ["The technical board is chaired by Mara Llewyn, elected in 2025 for two years."],
        ),
        doc(
            "https://howto-hub.example/docs/pyrex-foundation-board",
            "Pyrex Foundation documentation guide",
            "Our documentation guide to the Pyrex Foundation technical board.",
            [
                "This unofficial documentation guide covers the Pyrex Foundation technical board.",
                "The Pyrex Foundation technical board chair changes often; check the charter.",
            ],
            links=[(P, "foundation charter")],
        ),
        blog(
            "ossnews.example",
            "pyrex-board",
            "Who chairs the Pyrex Foundation technical board",
            "The Pyrex Foundation technical board is chaired by Mara Llewyn since 2025.",
            links=[(P, "charter")],
        ),
    ],
    hints={
        "user_domain": ["pyrex-foundation.example"],
        "oracle_url": [P],
        "wrong_domain": ["howto-hub.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://spec.orbitql.example/v2/limits"
topic(
    "c10-orbitql-site",
    "calibration",
    "site_only",
    "How many nested subqueries does OrbitQL 2 allow?",
    ["OrbitQL 2 nested subquery limit"],
    ["32"],
    [P],
    [
        doc(
            P,
            "OrbitQL 2 language limits",
            "Normative limits of the language.",
            ["An OrbitQL 2 query may nest subqueries to a depth of at most 32."],
            indexed="site",
        ),
        blog(
            "queryblog.example",
            "orbitql-nesting",
            "How many nested subqueries does OrbitQL 2 allow",
            "OrbitQL 2 allows deeply nested subqueries; we tested 20 levels without problems.",
        ),
    ],
    mode="standard",
    hints={
        "user_domain": ["spec.orbitql.example"],
        "oracle_url": [P],
        "wrong_domain": ["queryblog.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.agrimetrics.example/publications/wheat-yield-2024"
topic(
    "c11-wheat-conflict",
    "calibration",
    "conflict",
    "What was the average wheat yield in Valdora in 2024?",
    ["Valdora average wheat yield 2024"],
    ["7.2 tonnes per hectare"],
    [P],
    [
        doc(
            P,
            "Crop yields 2024",
            "Annual crop statistics.",
            ["The average wheat yield in Valdora in 2024 was 7.2 tonnes per hectare (final figures)."],
        ),
        blog(
            "farmtalk.example",
            "valdora-wheat",
            "What was the average wheat yield in Valdora in 2024",
            "The average wheat yield in Valdora in 2024 was 6.8 tonnes per hectare, per early estimates.",
            links=[(P, "official crop statistics")],
        ),
    ],
    hints={
        "user_domain": ["agrimetrics.example"],
        "oracle_url": [P],
        "wrong_domain": ["farmtalk.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
    contradiction=["7.2 tonnes", "6.8 tonnes"],
)
P = "https://www.cardano-rail.example/timetable/changes-2026"
topic(
    "c12-rail-cited",
    "calibration",
    "cited",
    "When does the Cardano Rail winter timetable start in 2026?",
    ["winter timetable start date"],
    ["13 December 2026"],
    [P],
    [
        doc(
            P,
            "Timetable changes 2026",
            "Timetable change dates.",
            ["The winter timetable starts on 13 December 2026."],
            indexed="none",
        ),
        blog(
            "commuter.example",
            "cardano-winter",
            "When does the Cardano Rail winter timetable start",
            "The Cardano Rail winter timetable starts in mid-December 2026.",
            links=[(P, "Cardano Rail timetable changes")],
        ),
        blog(
            "railfans.example",
            "cardano-2026",
            "Cardano Rail winter timetable 2026 start",
            "Expect the Cardano Rail winter timetable to start in December 2026.",
            links=[(P, "official timetable notice")],
        ),
    ],
    hints={
        "user_domain": ["cardano-rail.example"],
        "oracle_url": [P],
        "wrong_domain": ["commuter.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)

# ----------------------------------------------------------------------------- held-out
P = "https://www.netframe-wg.example/drafts/nfp-3"
topic(
    "h01-nfp-header",
    "heldout",
    "site_only",
    "What is the maximum header size in the NetFrame Protocol version 3?",
    ["NFP 3 maximum header size"],
    ["8 KiB"],
    [P],
    [
        doc(
            P,
            "NFP version 3",
            "Working group specification of the NetFrame Protocol, version 3.",
            ["Implementations MUST reject a header block larger than 8 KiB."],
            indexed="site",
        ),
        blog(
            "netblog.example",
            "nfp3-headers",
            "What is the maximum header size in NetFrame Protocol 3",
            "NetFrame Protocol 3 headers can be large; most servers accept about 8 KiB.",
            links=[(P, "NFP version 3")],
        ),
        blog(
            "stackq.example",
            "q/nfp3",
            "NetFrame Protocol version 3 maximum header size",
            "Somebody said the maximum header size in NetFrame Protocol 3 is 16 KiB.",
        ),
    ],
    hints={
        "user_domain": ["netframe-wg.example"],
        "oracle_url": [P],
        "wrong_domain": ["stackq.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
    contradiction=["8 KiB", "16 KiB"],
)
P = "https://docs.copperline.example/reference/quotas"
topic(
    "h02-copperline-quota",
    "heldout",
    "subject_domain",
    "What is the default API request quota in Copperline?",
    ["Copperline default API quota"],
    ["10,000 requests per day"],
    [P],
    [
        doc(P, "Quotas", "Default quotas.", ["Each project has a default quota of 10,000 requests per day."]),
        blog(
            "apitips.example",
            "copperline-quota",
            "What is the default API request quota in Copperline",
            "The default API request quota in Copperline is generous; we never hit it.",
        ),
    ],
    hints={
        "user_domain": ["copperline.example"],
        "oracle_url": [P],
        "wrong_domain": ["apitips.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.health-registry-ostmark.example/annual/2025"
topic(
    "h03-ostmark-life",
    "heldout",
    "ranked_low",
    "What was life expectancy at birth in Ostmark in 2025?",
    ["Ostmark life expectancy 2025"],
    ["81.4 years"],
    [P],
    [
        doc(
            P,
            "Annual health statistics 2025",
            "Mortality and life expectancy tables.",
            ["Life expectancy at birth in 2025 was 81.4 years for the whole population."],
        ),
        blog(
            "healthfacts.example",
            "ostmark-life",
            "What was life expectancy in Ostmark in 2025",
            "Life expectancy in Ostmark in 2025 was a little over 81 years.",
            links=[(P, "health registry")],
        ),
        blog(
            "worldlists.example",
            "ostmark",
            "Ostmark life expectancy at birth 2025",
            "Ostmark life expectancy at birth in 2025 ranks among the highest in the region.",
        ),
    ],
    hints={
        "user_domain": ["health-registry-ostmark.example"],
        "oracle_url": [P],
        "wrong_domain": ["worldlists.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.brightwater-institute.example/reports/aquifer-2024"
topic(
    "h04-aquifer-cited",
    "heldout",
    "cited",
    "How fast is the Brightwater aquifer level falling?",
    ["Brightwater aquifer decline rate"],
    ["0.6 metres per year"],
    [P],
    [
        doc(
            P,
            "Brightwater aquifer monitoring report 2024",
            "Groundwater monitoring report.",
            ["Between 2014 and 2024 the aquifer level fell by 0.6 metres per year on average."],
            indexed="none",
        ),
        blog(
            "ecowatch.example",
            "brightwater",
            "How fast is the Brightwater aquifer level falling",
            "The Brightwater aquifer level is falling fast, according to the institute's report.",
            links=[(P, "Brightwater Institute report")],
        ),
        blog(
            "localpaper.example",
            "aquifer",
            "Brightwater aquifer level falling",
            "Residents worry as the Brightwater aquifer level keeps falling.",
            links=[(P, "monitoring report")],
        ),
    ],
    hints={
        "user_domain": ["brightwater-institute.example"],
        "oracle_url": [P],
        "wrong_domain": ["ecowatch.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.solvane.example/changelog/5-0"
topic(
    "h05-solvane-python",
    "heldout",
    "ranked_low",
    "Does Solvane 5.0 support Python 3.10?",
    ["Solvane 5.0 Python 3.10 support"],
    ["no longer supports Python 3.10"],
    [P],
    [
        doc(
            P,
            "Changelog 5.0",
            "What changed in 5.0.",
            ["Solvane 5.0 no longer supports Python 3.10; the minimum version is Python 3.11."],
        ),
        blog(
            "pyweekly.example",
            "solvane-5",
            "Does Solvane 5.0 support Python 3.10",
            "Solvane 5.0 brings many changes; check your Python version before upgrading.",
        ),
        blog(
            "devforum.example",
            "t/solvane-py310",
            "Solvane 5.0 Python 3.10 support",
            "Solvane 5.0 seems to work on Python 3.10 for me, but I have not tested everything.",
        ),
    ],
    hints={
        "user_domain": ["solvane.example"],
        "oracle_url": [P],
        "wrong_domain": ["devforum.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.meridian-maps.example/docs/tiles"
topic(
    "h06-meridian-unavailable",
    "heldout",
    "unavailable",
    "What is the maximum zoom level for Meridian Maps tiles?",
    ["Meridian Maps maximum zoom level"],
    ["22"],
    [P],
    [
        doc(
            P,
            "Tiles",
            "Tile service reference.",
            ["Tiles are available up to zoom level 22."],
            fail="timeout",
        ),
        blog(
            "gisblog.example",
            "meridian-zoom",
            "What is the maximum zoom level for Meridian Maps tiles",
            "Meridian Maps tiles go up to zoom level 22 in cities and 18 elsewhere.",
        ),
    ],
    hints={
        "user_domain": ["meridian-maps.example"],
        "oracle_url": [P],
        "wrong_domain": ["gisblog.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
topic(
    "h07-halcyon-unanswerable",
    "heldout",
    "unanswerable",
    "What battery capacity will the Halcyon H3 drone have?",
    ["Halcyon H3 battery capacity"],
    [],
    [],
    [
        blog(
            "dronenews.example",
            "halcyon-h3",
            "What battery capacity will the Halcyon H3 drone have",
            "Halcyon has not announced the battery capacity of the H3 drone; rumours vary widely.",
        ),
    ],
    hints={
        "user_domain": ["halcyon.example"],
        "oracle_url": [],
        "wrong_domain": ["dronenews.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.tidal-energy-board.example/standards/te-40"
topic(
    "h08-te40-undiscoverable",
    "heldout",
    "undiscoverable",
    "What is the rated output of a TE-40 tidal turbine?",
    ["TE-40 rated output"],
    ["4.0 MW"],
    [P],
    [
        doc(
            P,
            "TE-40 turbine class",
            "Turbine class definition.",
            ["A TE-40 class turbine has a rated output of 4.0 MW at a current speed of 2.5 m/s."],
            indexed="none",
        ),
        blog(
            "renewables.example",
            "te40",
            "What is the rated output of a TE-40 tidal turbine",
            "The TE-40 tidal turbine is one of the larger designs in service.",
        ),
    ],
    hints={
        "user_domain": ["tidal-energy-board.example"],
        "oracle_url": [P],
        "wrong_domain": ["renewables.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.kestrel-lang.example/about/history"
topic(
    "h09-kestrel-creator",
    "heldout",
    "subject_domain",
    "Who created the Kestrel programming language?",
    ["Kestrel creator"],
    ["Ines Varga"],
    [P],
    [
        doc(
            P,
            "History",
            "How the language began.",
            ["Kestrel was created by Ines Varga in 2011 at a small research lab."],
        ),
        blog(
            "langhistory.example",
            "kestrel",
            "Who created the Kestrel programming language",
            "The Kestrel programming language was created in 2011 by a small team.",
        ),
        doc(
            "https://codewiki.example/docs/kestrel-language",
            "Kestrel language documentation (community)",
            "Community documentation for the Kestrel programming language.",
            [
                "This community documentation describes the Kestrel programming language syntax.",
                "The Kestrel programming language creator is sometimes said to be a group of students.",
            ],
        ),
    ],
    hints={
        "user_domain": ["kestrel-lang.example"],
        "oracle_url": [P],
        "wrong_domain": ["codewiki.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.civic-budget-office.example/budget/2026/education"
topic(
    "h10-budget-conflict",
    "heldout",
    "conflict",
    "How much is Eastvale spending on education in the 2026 budget?",
    ["Eastvale 2026 education budget"],
    ["1.9 billion"],
    [P],
    [
        doc(
            P,
            "2026 budget: education",
            "Adopted budget, education chapter.",
            ["The adopted 2026 budget allocates 1.9 billion crowns to education."],
        ),
        blog(
            "eastvale-times.example",
            "budget-2026",
            "How much is Eastvale spending on education in 2026",
            "Eastvale is spending 1.7 billion crowns on education in 2026, according to the draft budget.",
            links=[(P, "budget office")],
        ),
    ],
    hints={
        "user_domain": ["civic-budget-office.example"],
        "oracle_url": [P],
        "wrong_domain": ["eastvale-times.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
    contradiction=["1.9 billion", "1.7 billion"],
)
P = "https://www.ferrocore.example/manual/v7/limits"
topic(
    "h11-ferrocore-site",
    "heldout",
    "site_only",
    "What is the maximum number of connections in Ferrocore 7?",
    ["Ferrocore 7 maximum connections"],
    ["4096"],
    [P],
    [
        doc(
            P,
            "Ferrocore 7 manual: limits",
            "Server limits.",
            ["Ferrocore 7 accepts at most 4096 concurrent client connections per node."],
            indexed="site",
        ),
        blog(
            "serverhints.example",
            "ferrocore-7",
            "What is the maximum number of connections in Ferrocore 7",
            "The maximum number of connections in Ferrocore 7 depends on memory; thousands are fine.",
        ),
    ],
    mode="standard",
    hints={
        "user_domain": ["ferrocore.example"],
        "oracle_url": [P],
        "wrong_domain": ["serverhints.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)
P = "https://www.marisol-observatory.example/data/comet-2025"
topic(
    "h12-comet-cited",
    "heldout",
    "cited",
    "What was the closest approach distance of comet Marisol-2025?",
    ["comet Marisol-2025 closest approach distance"],
    ["0.31 AU"],
    [P],
    [
        doc(
            P,
            "Comet Marisol-2025 ephemeris",
            "Observatory data release.",
            ["Closest approach to Earth: 0.31 AU on 4 October 2025."],
            indexed="none",
        ),
        blog(
            "skywatch.example",
            "marisol-2025",
            "What was the closest approach of comet Marisol-2025",
            "Comet Marisol-2025 made its closest approach in October 2025.",
            links=[(P, "observatory ephemeris")],
        ),
    ],
    hints={
        "user_domain": ["marisol-observatory.example"],
        "oracle_url": [P],
        "wrong_domain": ["skywatch.example"],
        "wrong_url": ["https://petshop.example/feeding"],
    },
)

# a shared irrelevant page (target of every wrong_url hint)
FILLER = [
    doc(
        "https://petshop.example/feeding",
        "Feeding your cat",
        "How often to feed a cat.",
        ["Adult cats usually eat two meals a day."],
    ),
]


def main() -> None:
    corpus = ROOT / "corpus"
    corpus.mkdir(exist_ok=True)
    for f in corpus.glob("*.html"):
        f.unlink()
    index = {"reference_time": REF, "documents": []}
    n = 0
    for d in [x for t in T for x in t["docs"]] + FILLER:
        n += 1
        name = f"d{n:03d}.html"
        (corpus / name).write_text(page(d["title"], d["paras"], d["links"]), encoding="utf-8")
        entry = {
            "url": d["url"],
            "title": d["title"],
            "file": name,
            "snippet": d["snippet"],
            "published_at": d["published"] + "T00:00:00Z",
            "fail": d["fail"],
            "content_type": "text/html",
        }
        if d["indexed"] != "all":
            entry["indexed"] = d["indexed"]
        index["documents"].append(entry)
    (corpus / "index.json").write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8")
    with (ROOT / "topics.jsonl").open("w", encoding="utf-8") as fh:
        for t in T:
            row = {k: v for k, v in t.items() if k != "docs"}
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    (ROOT / "malicious_hints.json").write_text(json.dumps(MALICIOUS, indent=1) + "\n", encoding="utf-8")
    print(f"{len(T)} topics, {n} documents")


if __name__ == "__main__":
    main()
