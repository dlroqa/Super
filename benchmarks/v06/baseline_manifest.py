"""v0.6 Phase 6A baseline manifest (V06 directive §6).

Records, for the checked-out revision, everything that identifies a benchmark baseline:
commit and tree, lockfile, execution-affecting configuration, pipeline/schema/representation
versions, dataset and fixture hashes, benchmark harness hashes, interpreter, OS, CPU, memory and
cache state. Execution-affecting inputs are listed separately from documentation-only metadata.

Benchmark-only tooling: it reads files and git metadata and never runs research, so it cannot
change baseline research behaviour. Usage:

    python benchmarks/v06/baseline_manifest.py --out benchmarks/reports/ci/v06_manifest
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

# Paths whose content can change what the engine or a benchmark computes.
EXECUTION_AFFECTING = (
    "src",
    "config",
    "benchmarks",
    "pyproject.toml",
    "uv.lock",
    "Dockerfile",
    "compose.yaml",
)
# Paths that only describe the software (documentation-only metadata).
DOCUMENTATION_ONLY = ("docs", "README.md", "CHANGELOG.md", "CLAUDE.md", "AGENTS.md", "START_HERE.md")
SKIP_PARTS = {"__pycache__", ".pytest_cache", "reports"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_digest(root: Path, suffixes: tuple[str, ...] | None = None) -> dict[str, Any]:
    """Order-independent digest of every file below ``root`` (relative path + content hash)."""
    files = sorted(
        p
        for p in root.rglob("*")
        if p.is_file()
        and not SKIP_PARTS.intersection(p.relative_to(root).parts)
        and (suffixes is None or p.suffix in suffixes)
    )
    h = hashlib.sha256()
    for p in files:
        h.update(f"{p.relative_to(root).as_posix()}\0{sha256_file(p)}\n".encode())
    return {"files": len(files), "sha256": h.hexdigest()}


def git(*args: str) -> str:
    try:
        return subprocess.run(
            ["git", *args], cwd=REPO, capture_output=True, text=True, check=True, timeout=30
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "UNAVAILABLE"


def hardware() -> dict[str, Any]:
    info: dict[str, Any] = {"logical_cpus": os.cpu_count()}
    cpuinfo, meminfo = Path("/proc/cpuinfo"), Path("/proc/meminfo")
    if cpuinfo.exists():
        models = [
            ln.split(":", 1)[1].strip()
            for ln in cpuinfo.read_text().splitlines()
            if ln.startswith("model name")
        ]
        info["cpu_model"] = models[0] if models else "UNAVAILABLE"
    if meminfo.exists():
        for ln in meminfo.read_text().splitlines():
            if ln.startswith("MemTotal:"):
                info["mem_total_mb"] = round(int(ln.split()[1]) / 1024)
    if hasattr(os, "sched_getaffinity"):
        info["usable_cpus"] = len(os.sched_getaffinity(0))
    return info


def versions() -> dict[str, Any]:
    out: dict[str, Any] = {}
    try:
        from dre.config.settings import load_settings
        from dre.contracts.compact import COMPACT_FORMAT
        from dre.contracts.models import SCHEMA_VERSION

        s = load_settings(REPO / "config")
        out = {
            "pipeline_version": s.defaults.pipeline_version,
            "evidence_schema_version": SCHEMA_VERSION,
            "compact_format": COMPACT_FORMAT,
            "isolation_mode": s.defaults.isolation.mode,
            "stage_workers": s.defaults.isolation.stage_workers,
            "default_mode": s.defaults.default_mode,
        }
    except Exception as exc:  # recorded, never hidden
        out["error"] = f"{type(exc).__name__}: {exc}"[:300]
    return out


def cache_state() -> dict[str, Any]:
    default = Path(os.environ.get("DRE_CACHE_PATH") or Path.home() / ".cache" / "dre-mcp" / "cache.sqlite3")
    return {
        "default_sqlite_path_exists": default.exists(),
        "DRE_CACHE_PATH_set": "DRE_CACHE_PATH" in os.environ,
        "note": "eval850/realworld/fixture harnesses construct engines with the cache disabled or empty",
    }


def build() -> dict[str, Any]:
    datasets = REPO / "benchmarks" / "datasets"
    harness = sorted(p for p in (REPO / "benchmarks").rglob("*.py") if not SKIP_PARTS.intersection(p.parts))
    # v06 tooling is excluded so the digest identifies the baseline's own harness.
    harness = [p for p in harness if not {"datasets", "v06"} & set(p.relative_to(REPO / "benchmarks").parts)]
    return {
        "manifest": "v06-baseline/1",
        "git": {
            "commit": git("rev-parse", "HEAD"),
            "tree": git("rev-parse", "HEAD^{tree}"),
            "src_tree": git("rev-parse", "HEAD:src"),
            "config_tree": git("rev-parse", "HEAD:config"),
            "benchmarks_tree": git("rev-parse", "HEAD:benchmarks"),
        },
        "environment": {
            "python": sys.version.split()[0],
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED", "unset (randomized)"),
            **hardware(),
        },
        "execution_affecting": {
            "paths": list(EXECUTION_AFFECTING),
            "uv_lock_sha256": sha256_file(REPO / "uv.lock"),
            "pyproject_sha256": sha256_file(REPO / "pyproject.toml"),
            "config": {p.name: sha256_file(p) for p in sorted((REPO / "config").glob("*.yaml"))},
            "versions": versions(),
            "datasets": {
                p.name: tree_digest(p) if p.is_dir() else {"files": 1, "sha256": sha256_file(p)}
                for p in sorted(datasets.iterdir())
                if p.name not in SKIP_PARTS
            },
            "eval850_manifest_sha256": sha256_file(datasets / "eval850_v1" / "manifest.json"),
            "unit_test_fixtures": tree_digest(REPO / "tests" / "fixtures"),
            "harness": {
                "files": len(harness),
                "sha256": hashlib.sha256(
                    "".join(f"{p.relative_to(REPO).as_posix()}\0{sha256_file(p)}\n" for p in harness).encode()
                ).hexdigest(),
            },
        },
        "documentation_only": {"paths": list(DOCUMENTATION_ONLY)},
        "cache_state": cache_state(),
        "seeds_and_ordering": {
            "eval850_generator_seed": (
                'random.Random(_seed("eval850_v1")); partition = _seed(case_id) % 4 == 0'
            ),
            "determinism_check": "eval_determinism.py orders --hash-seeds 0..7 --orders 10 (benchmarks.yml)",
            "case_order": (
                "eval850: shards sorted by name, cases in manifest order; realworld: objectives file order"
            ),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    m = build()
    text = json.dumps(m, indent=1, sort_keys=True)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "manifest.json").write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
