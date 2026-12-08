"""REG-011 determinism investigation (V05-RC §15): replayable evidence, fixture corpus only.

1. ``orders``: for each objective, runs explicit fetch completion orders (seeded per-URL delays)
   in this process and prints one hash per distinct packet. Run it under several
   ``PYTHONHASHSEED`` values (``--hash-seeds``) to cover hash randomization: each seed is a
   separate interpreter, and packets are compared across processes too.
2. ``clock``: pins the engine clock to instants ``--step`` seconds apart and counts packet
   changes. Wall time is an input (freshness scores), so some change is expected and legitimate.

Packets are compared without per-run values (request id, timestamps, elapsed time).

    python benchmarks/eval_determinism.py orders --hash-seeds 0,1,2,3 --orders 10
    python benchmarks/eval_determinism.py clock --step 600 --n 1440
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import anyio

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO))

from tests.conftest import CORPUS, comparable  # noqa: E402

from dre.cache.store import Cache  # noqa: E402
from dre.config.settings import load_settings  # noqa: E402
from dre.orchestration.factory import create_engine  # noqa: E402

REQS = [
    {"objective": "When was Quillon 4.2 released?", "required_facts": ["Quillon 4.2 release date"]},
    {"objective": "Compare Quillon 4.2 and Brindle 2.0 on indexing time and peak memory.", "mode": "deep"},
    {"objective": "Which Quillon versions does advisory QSA-2025-03 affect, and which fixes it?"},
]
NOW = datetime(2026, 12, 7, 23, 19, 39, 123457, tzinfo=UTC)


def _hash(p: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()[:12]


async def _packet(req: dict[str, Any], *, order_key: str | None, now: datetime) -> dict[str, Any]:
    eng = create_engine(
        load_settings(REPO / "config"),
        backend="fixture",
        fixture_dir=CORPUS,
        cache=Cache(sqlite_path=None, l1_max_entries=0, enabled=False),
    )
    eng._clock = lambda: now
    if order_key is not None:
        real = eng.fetcher.fetch

        async def ordered(url: str, **kw: Any) -> Any:
            await anyio.sleep(
                (int(hashlib.sha256((url + order_key).encode()).hexdigest()[:6], 16) % 7) * 0.004
            )
            return await real(url, **kw)

        eng.fetcher.fetch = ordered  # type: ignore[method-assign]
    try:
        return comparable(await eng.research(req))
    finally:
        await eng.aclose()


async def _orders(n: int) -> dict[str, dict[str, list[int]]]:
    out: dict[str, dict[str, list[int]]] = {}
    for i, req in enumerate(REQS):
        hs: dict[str, list[int]] = {}
        for k in range(n):
            hs.setdefault(_hash(await _packet(req, order_key=f"perm{k}", now=NOW)), []).append(k)
        out[str(i)] = hs
    return out


async def _clock(step: int, n: int) -> dict[str, Any]:
    prev, changes = None, []
    for k in range(n):
        h = _hash(await _packet(REQS[0], order_key=None, now=NOW + timedelta(seconds=k * step)))
        if prev is not None and h != prev:
            changes.append(k * step)
        prev = h
    return {"hours": n * step / 3600, "step_s": step, "changes": len(changes), "at_s": changes}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["orders", "clock", "_orders"])
    ap.add_argument("--orders", type=int, default=10)
    ap.add_argument("--hash-seeds", default="0,1,2,3")
    ap.add_argument("--step", type=int, default=600)
    ap.add_argument("--n", type=int, default=1440)
    args = ap.parse_args()
    if args.mode == "_orders":
        print(json.dumps(anyio.run(_orders, args.orders)))
        return 0
    if args.mode == "clock":
        print(json.dumps(anyio.run(_clock, args.step, args.n)))
        return 0
    per_seed = {}
    for seed in args.hash_seeds.split(","):
        env = {**os.environ, "PYTHONHASHSEED": seed}
        cmd = [sys.executable, "-W", "ignore", __file__, "_orders", "--orders", str(args.orders)]
        res = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
        per_seed[seed] = json.loads(res.stdout.strip().splitlines()[-1])
    distinct = {
        i: sorted({h for s in per_seed.values() for h in s[i]}) for i in per_seed[next(iter(per_seed))]
    }
    print(json.dumps({"hash_seeds": list(per_seed), "orders": args.orders, "distinct_packets": distinct}))
    return 0 if all(len(v) == 1 for v in distinct.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
