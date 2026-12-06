"""Ranking-weight calibration on a labelled candidate set (REQ-RANK-005, V04 §14, ADR-0024).

Offline and deterministic. For each case of ``benchmarks/datasets/ranking_v1`` it runs the
engine's own ranking path on the stored search results: ``fuse`` (RRF), ``score_candidates``
(BM25 lexical, authority, freshness, coverage, with the configured BM25 parameters, overrides and
primary-source signal), then ``select_sources`` (per-domain cap, reserved primary slot) with the
mode's source target (quick 3, standard 6). Labels are used only for scoring the outcome.

It measures, per weight vector:

- candidate level: nDCG@k of the full ranked list (graded: primary 2, secondary 1);
- selection level (what would be fetched): primary selected, any answering source selected
  (first-call answerability proxy), share of selected sources that answer, both sides of a
  labelled conflict kept, both entities of a comparison covered;
- failure split: *retrieval* failure (no answering candidate was returned at all; no ranking can
  fix it) versus *ranking* failure (an answering or primary candidate was returned but not
  selected).

Calibration: an exhaustive grid over lexical, authority, freshness and coverage weights in steps
of 0.1 (semantic is off in the baseline and is not calibrated), scored on the ``calibration``
partition only by mean nDCG@k (candidate level). The best vector and the
current defaults are then evaluated on ``heldout``. ``ADOPTION_RULE`` was fixed before the
first held-out run; the report states whether it was met. Meeting it is necessary, not
sufficient: adoption also needs the engine-level benchmarks not to regress (ADR-0024). The
script never edits configuration.

Usage: python benchmarks/eval_ranking.py [--out DIR]
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "benchmarks"))

from run_benchmarks import git_commit  # noqa: E402

from dre import __version__  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.contracts.models import SearchResult  # noqa: E402
from dre.ranking.scoring import effective_weights, fuse, score_candidates, select_sources  # noqa: E402

DATASET = REPO / "benchmarks/datasets/ranking_v1/cases.jsonl"
K = {"quick": 3, "standard": 6}
SIGNALS = ("lexical", "authority", "freshness", "coverage")
STEP = 10  # grid resolution: weights are multiples of 1/STEP

# Pre-registered before the first held-out evaluation (ADR-0024). Calibration chooses the vector
# with the highest mean nDCG@k on the calibration partition (ties: closest to the defaults in
# L1). The held-out rule is met only if, on the held-out partition, the chosen vector:
ADOPTION_RULE = {
    "min_ndcg_gain": 0.02,  # raises mean nDCG@k by at least 0.02 absolute
    "no_drop": ["primary_selected", "answerable", "conflict_kept", "comparison_covered"],
    "max_category_ndcg_drop": 0.05,  # and lowers no category's mean nDCG@k by more than 0.05
}


def _load(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _dcg(gains: list[int]) -> float:
    return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(gains))


def evaluate_case(case: dict[str, Any], weights: dict[str, float], settings: Any) -> dict[str, Any]:
    r = settings.ranking
    req = case["request"]
    k = K[req["mode"]]
    labels = case["labels"]
    lists: dict[str, list[SearchResult]] = {}
    for x in case["results"]:
        lists.setdefault(x["query"], []).append(
            SearchResult(
                url=x["url"],
                title=x["title"],
                snippet=x["snippet"],
                provider="fixture",
                rank=x["rank"],
                query=x["query"],
                published_at=x["published_at"],
                retrieved_at=case["reference_time"],
            )
        )
    ranked = score_candidates(
        fuse(list(lists.values()), k=r.rrf_k),
        objective=req["objective"],
        required_facts=req["required_facts"],
        freshness=req["freshness"],
        now=datetime.fromisoformat(case["reference_time"].replace("Z", "+00:00")),
        weights=weights,
        semantic_enabled=False,
        authority_overrides=dict(r.authority_overrides),
        k1=r.bm25.k1,
        b=r.bm25.b,
        primary_source_signal=r.primary_source_signal,
    )
    chosen = select_sources(
        ranked,
        limit=k,
        per_domain=settings.defaults.scheduling.max_fetches_per_domain,
        reserve_primary=r.primary_source_signal,
    )
    lab = [labels[c.url] for c in ranked]
    sel = [labels[c.url] for c in chosen]
    grades = sorted((v["grade"] for v in labels.values()), reverse=True)
    has_rel = any(g > 0 for g in grades)
    has_primary = any(g == 2 for g in grades)
    ideal = _dcg(grades[:k])
    out: dict[str, Any] = {
        "id": case["id"],
        "category": case["category"],
        "partition": case["partition"],
        "k": k,
        "ndcg": round(_dcg([v["grade"] for v in lab[:k]]) / ideal, 4) if ideal > 0 else None,
        "selection_ndcg": round(_dcg(sorted((v["grade"] for v in sel), reverse=True)) / ideal, 4)
        if ideal > 0
        else None,
        "primary_selected": any(v["grade"] == 2 for v in sel) if has_primary else None,
        "answerable": any(v["grade"] > 0 for v in sel) if has_rel else None,
        "answering_share": round(sum(v["grade"] > 0 for v in sel) / len(sel), 4) if sel and has_rel else None,
        "selected": [c.url for c in chosen],
    }
    sides = {v["conflict"] for v in labels.values() if v["conflict"]}
    out["conflict_kept"] = ({v["conflict"] for v in sel if v["conflict"]} >= sides) if sides else None
    ents = {e for v in labels.values() if v["entity"] for e in v["entity"]}
    out["comparison_covered"] = (
        ({e for v in sel if v["entity"] for e in v["entity"]} >= ents) if ents else None
    )
    if not has_rel:
        out["failure"] = "retrieval"  # nothing returned answers: ranking cannot help
    elif not out["answerable"] or (has_primary and not out["primary_selected"]):
        out["failure"] = "ranking"
    else:
        out["failure"] = None
    return out


def _mean(xs: list[Any]) -> float | None:
    v = [float(x) for x in xs if x is not None]
    return round(sum(v) / len(v), 4) if v else None


METRICS = (
    "ndcg",
    "selection_ndcg",
    "primary_selected",
    "answerable",
    "answering_share",
    "conflict_kept",
    "comparison_covered",
)


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    s: dict[str, Any] = {m: _mean([r[m] for r in rows]) for m in METRICS}
    s["cases"] = len(rows)
    s["retrieval_failures"] = sum(r["failure"] == "retrieval" for r in rows)
    s["ranking_failures"] = sum(r["failure"] == "ranking" for r in rows)
    return s


def by_category(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    cats: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        cats.setdefault(r["category"], []).append(r)
    return {c: summarize(v) for c, v in cats.items()}


def run(cases: list[dict[str, Any]], weights: dict[str, float], settings: Any) -> list[dict[str, Any]]:
    return [evaluate_case(c, weights, settings) for c in cases]


def grid() -> list[dict[str, float]]:
    out = []
    for combo in itertools.product(range(STEP + 1), repeat=len(SIGNALS)):
        if sum(combo) == STEP:
            out.append({s: n / STEP for s, n in zip(SIGNALS, combo, strict=True)})
    return out


def l1(a: dict[str, float], b: dict[str, float]) -> float:
    return sum(abs(a.get(s, 0) - b.get(s, 0)) for s in SIGNALS)


def decide(
    default: dict[str, Any], chosen: dict[str, Any], cats_d: dict[str, Any], cats_c: dict[str, Any]
) -> dict[str, Any]:
    reasons = []
    gain = (chosen["ndcg"] or 0) - (default["ndcg"] or 0)
    if gain < ADOPTION_RULE["min_ndcg_gain"]:
        reasons.append(f"held-out nDCG gain {gain:+.4f} < {ADOPTION_RULE['min_ndcg_gain']}")
    for m in ADOPTION_RULE["no_drop"]:
        if default[m] is not None and chosen[m] is not None and chosen[m] < default[m]:
            reasons.append(f"held-out {m} falls {default[m]} -> {chosen[m]}")
    for c, d in cats_d.items():
        if d["ndcg"] is not None and cats_c[c]["ndcg"] is not None:
            drop = d["ndcg"] - cats_c[c]["ndcg"]
            if drop > ADOPTION_RULE["max_category_ndcg_drop"]:
                reasons.append(f"held-out category {c} nDCG falls by {drop:.4f}")
    return {"heldout_rule_met": not reasons, "ndcg_gain": round(gain, 4), "reasons": reasons}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", type=Path, default=DATASET)
    ap.add_argument("--out", type=Path, default=REPO / "benchmarks/reports/local/ranking")
    args = ap.parse_args()
    settings = load_settings()
    cases = _load(args.dataset)
    cal = [c for c in cases if c["partition"] == "calibration"]
    held = [c for c in cases if c["partition"] == "heldout"]
    default = {s: round(v, 4) for s, v in effective_weights(dict(settings.ranking.weights), False).items()}

    # calibration only: every grid vector, then the defaults
    scored = []
    for w in [*grid(), default]:
        s = summarize(run(cal, w, settings))
        scored.append((s["ndcg"] or 0.0, -l1(w, default), w, s))
    scored.sort(key=lambda t: (-t[0], -t[1]))
    best_w = scored[0][2]
    ndcgs = [t[0] for t in scored]

    # held-out: evaluated once, for the defaults and the chosen vector
    rows = {
        "default": {"calibration": run(cal, default, settings), "heldout": run(held, default, settings)},
        "chosen": {"calibration": run(cal, best_w, settings), "heldout": run(held, best_w, settings)},
    }
    summ = {v: {p: summarize(r) for p, r in parts.items()} for v, parts in rows.items()}
    cats = {v: {p: by_category(r) for p, r in parts.items()} for v, parts in rows.items()}
    decision = decide(
        summ["default"]["heldout"],
        summ["chosen"]["heldout"],
        cats["default"]["heldout"],
        cats["chosen"]["heldout"],
    )

    # per-signal ablation on held-out (one signal at zero, the rest renormalized)
    ablation = {}
    for s in SIGNALS:
        w = {k: (0.0 if k == s else v) for k, v in default.items()}
        ablation[f"without_{s}"] = summarize(run(held, w, settings))["ndcg"]

    report = {
        "benchmark": "ranking_v1",
        "kind": "ranking",
        "commit": git_commit(),
        "dre_version": __version__,
        "dataset": {"cases": len(cases), "calibration": len(cal), "heldout": len(held)},
        "weights": {"default_effective": default, "chosen": best_w, "grid_size": len(scored) - 1},
        "adoption_rule": ADOPTION_RULE,
        "decision": decision,
        "calibration_ndcg_spread": {
            "max": round(max(ndcgs), 4),
            "min": round(min(ndcgs), 4),
            "top5": [{"weights": t[2], "ndcg": round(t[0], 4)} for t in scored[:5]],
        },
        "summary": {
            "default_heldout_ndcg": summ["default"]["heldout"]["ndcg"],
            "chosen_heldout_ndcg": summ["chosen"]["heldout"]["ndcg"],
            "default_calibration_ndcg": summ["default"]["calibration"]["ndcg"],
            "chosen_calibration_ndcg": summ["chosen"]["calibration"]["ndcg"],
            "heldout_retrieval_failures": summ["default"]["heldout"]["retrieval_failures"],
            "heldout_ranking_failures_default": summ["default"]["heldout"]["ranking_failures"],
            "heldout_ranking_failures_chosen": summ["chosen"]["heldout"]["ranking_failures"],
            "heldout_rule_met": decision["heldout_rule_met"],
            "default_heldout_primary_selected": summ["default"]["heldout"]["primary_selected"],
            "default_heldout_answerable": summ["default"]["heldout"]["answerable"],
            "default_heldout_conflict_kept": summ["default"]["heldout"]["conflict_kept"],
            "default_heldout_comparison_covered": summ["default"]["heldout"]["comparison_covered"],
        },
        "partitions": summ,
        "categories": cats,
        "ablation_heldout_ndcg": ablation,
        "cases": [r for parts in rows["default"].values() for r in parts],
        "cases_chosen": [r for parts in rows["chosen"].values() for r in parts],
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    (args.out / "report.md").write_text(render(report), encoding="utf-8")
    print(render(report))
    return 0


def render(r: dict[str, Any]) -> str:
    w = r["weights"]
    lines = [
        "# Ranking calibration (ranking_v1)",
        "",
        f"- Commit: `{r['commit']}`; cases: {r['dataset']}",
        f"- Default (effective, semantic off): {w['default_effective']}",
        f"- Chosen on calibration: {w['chosen']} (grid of {w['grid_size']})",
        f"- Held-out rule met: {'yes' if r['decision']['heldout_rule_met'] else 'no'}; "
        f"held-out nDCG gain {r['decision']['ndcg_gain']:+.4f}; "
        f"reasons: {r['decision']['reasons'] or 'none'}",
        "- Meeting the rule does not change the defaults: a vector is adopted only if the engine-level",
        "  benchmarks (fixture, discovery_v1) do not regress either (ADR-0024). This script never edits",
        "  configuration.",
        "",
        "| weights | partition | " + " | ".join(METRICS) + " | retrieval fail | ranking fail |",
        "|---|---|" + "---:|" * (len(METRICS) + 2),
    ]
    for v, parts in r["partitions"].items():
        for p, s in parts.items():
            lines.append(f"| {v} | {p} | " + " | ".join(str(s[m]) for m in METRICS)
                         + f" | {s['retrieval_failures']} | {s['ranking_failures']} |")  # fmt: skip
    lines += ["", "## Held-out nDCG@k by category", "", "| category | default | chosen |", "|---|---:|---:|"]
    for c, d in r["categories"]["default"]["heldout"].items():
        lines.append(f"| {c} | {d['ndcg']} | {r['categories']['chosen']['heldout'][c]['ndcg']} |")
    lines += ["", "## Held-out ablation (defaults, one signal removed)", ""]
    lines += [f"- {k}: {v}" for k, v in r["ablation_heldout_ndcg"].items()]
    lines += [
        "",
        "Calibration nDCG across the grid: "
        f"{r['calibration_ndcg_spread']['min']} to {r['calibration_ndcg_spread']['max']}",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
