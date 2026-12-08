#!/usr/bin/env python3
"""Release mechanics without publishing (REQ-GOV-008, V05 §31).

    python scripts/release_check.py verify DIST_A DIST_B   # reproducibility, metadata, contents
    python scripts/release_check.py sbom --out FILE        # CycloneDX 1.5 SBOM from uv.lock

``verify`` checks the following and writes ``DIST_A/SHA256SUMS``:

- two independent builds are byte-identical;
- wheel and sdist metadata match ``pyproject.toml``;
- the bundled configuration is present;
- no secrets, caches or virtualenvs are packaged;
- no license is declared (none has been selected; REQ-GOV-007).

``sbom`` lists the runtime dependency closure of the project in ``uv.lock``, with dev and
benchmark groups excluded and optional extras marked ``optional``. Each component carries the
locked sdist and wheel hashes. The output is deterministic: no timestamp, and the serial number
is derived from the content.

Nothing here uploads or publishes. The CI job that runs it uploads no artifact, because Actions
artifacts of a public repository are not private.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tarfile
import tomllib
import uuid
import zipfile
from email.message import Message
from email.parser import HeaderParser
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
FORBIDDEN = re.compile(
    r"(^|/)(\.env(\.[^/]*)?|\.venv|__pycache__|\.git|\.pytest_cache|\.mypy_cache|\.ruff_cache|"
    r"node_modules|[^/]*\.pem|[^/]*\.key|id_rsa[^/]*|clients\.ya?ml|[^/]*\.sqlite3?|[^/]*\.pyc)(/|$)"
)
CONFIG = ("budgets", "cache", "defaults", "providers", "ranking", "security")
REQUIRED_WHEEL = ("dre/__init__.py", *(f"dre/_config/{c}.yaml" for c in CONFIG))


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _req(d: str) -> str:
    """Canonical requirement text: no spaces, single quotes, specifiers sorted."""
    d = re.sub(r"\s+", "", d).replace('"', "'")
    req, _, marker = d.partition(";")
    m = re.match(r"^([A-Za-z0-9._-]+(?:\[[^\]]*\])?)(.*)$", req)
    if m is None:
        return d
    name, spec = m.groups()
    out = norm(name) + ",".join(sorted(x for x in spec.split(",") if x))
    return f"{out};{marker}" if marker else out


# ------------------------------------------------------------------ verify
def _artifacts(d: Path) -> dict[str, Path]:
    found = {p.name: p for p in sorted(d.iterdir()) if p.name.endswith((".whl", ".tar.gz"))}
    wheels = [n for n in found if n.endswith(".whl")]
    sdists = [n for n in found if n.endswith(".tar.gz")]
    if len(wheels) != 1 or len(sdists) != 1:
        raise SystemExit(f"{d}: expected exactly one wheel and one sdist, found {sorted(found)}")
    return found


def _wheel(whl: Path) -> tuple[Message, list[str]]:
    with zipfile.ZipFile(whl) as z:
        names = z.namelist()
        meta = next(n for n in names if n.endswith(".dist-info/METADATA"))
        return HeaderParser().parsestr(z.read(meta).decode()), names


def _sdist(sd: Path) -> tuple[Message, list[str]]:
    with tarfile.open(sd) as t:
        members = t.getmembers()
        info = next(m for m in members if m.name.count("/") == 1 and m.name.endswith("/PKG-INFO"))
        f = t.extractfile(info)
        if f is None:
            raise SystemExit(f"{sd}: unreadable PKG-INFO")
        return HeaderParser().parsestr(f.read().decode()), [m.name.split("/", 1)[-1] for m in members]


def verify(dist_a: Path, dist_b: Path, pyproject: Path) -> list[str]:
    errors: list[str] = []
    a, b = _artifacts(dist_a), _artifacts(dist_b)
    if sorted(a) != sorted(b):
        errors.append(f"artifact names differ: {sorted(a)} vs {sorted(b)}")
    for name in sorted(set(a) & set(b)):
        ha, hb = sha256(a[name]), sha256(b[name])
        if ha != hb:
            errors.append(f"{name}: not reproducible ({ha[:12]} vs {hb[:12]})")
    proj = tomllib.loads(pyproject.read_text())["project"]
    expected = sorted(
        [_req(d) for d in proj["dependencies"]]
        + [
            _req(f"{d}; extra == '{x}'")
            for x, ds in proj.get("optional-dependencies", {}).items()
            for d in ds
        ]
    )
    whl = next(p for n, p in a.items() if n.endswith(".whl"))
    sd = next(p for n, p in a.items() if n.endswith(".tar.gz"))
    for label, (meta, names) in (("wheel", _wheel(whl)), ("sdist", _sdist(sd))):
        if norm(str(meta["Name"])) != norm(proj["name"]) or meta["Version"] != proj["version"]:
            errors.append(f"{label}: name/version {meta['Name']} {meta['Version']} != pyproject")
        if meta["Requires-Python"] != proj["requires-python"]:
            errors.append(f"{label}: Requires-Python {meta['Requires-Python']} != {proj['requires-python']}")
        declared = sorted(_req(d) for d in meta.get_all("Requires-Dist") or [])
        if declared != expected:
            errors.append(f"{label}: Requires-Dist differs from pyproject: {declared} vs {expected}")
        if meta["License"] or meta["License-Expression"] or meta.get_all("License-File"):
            errors.append(f"{label}: declares a license, but none is selected (REQ-GOV-007)")
        bad = [n for n in names if FORBIDDEN.search(n)]
        if bad:
            errors.append(f"{label}: forbidden paths packaged: {bad[:5]}")
        if label == "wheel":
            missing = [r for r in REQUIRED_WHEEL if r not in names]
            if missing:
                errors.append(f"wheel: missing {missing}")
            if any(n.startswith("tests/") for n in names):
                errors.append("wheel: tests are packaged")
    (dist_a / "SHA256SUMS").write_text("".join(f"{sha256(p)}  {n}\n" for n, p in sorted(a.items())))
    return errors


# ------------------------------------------------------------------ SBOM
def closure(lock: dict[str, Any], project: str) -> dict[tuple[str, str], str]:
    """(name, version) -> "required" or "optional", for the project's runtime closure."""
    by_name: dict[str, list[dict[str, Any]]] = {}
    for p in lock["package"]:
        by_name.setdefault(norm(p["name"]), []).append(p)
    root = by_name[norm(project)][0]
    stack: list[tuple[dict[str, Any], str]] = [(d, "required") for d in root.get("dependencies", [])]
    for deps in root.get("optional-dependencies", {}).values():
        stack += [(d, "optional") for d in deps]
    out: dict[tuple[str, str], str] = {}
    seen: set[tuple[str, str, tuple[str, ...], str]] = set()
    while stack:
        dep, scope = stack.pop()
        candidates = by_name.get(norm(dep["name"]), [])
        if "version" in dep:
            candidates = [c for c in candidates if c["version"] == dep["version"]]
        if not candidates:
            raise SystemExit(f"uv.lock: dependency {dep['name']} is not locked")
        extras = tuple(sorted(dep.get("extra", [])))
        for pkg in candidates:
            key = (pkg["name"], pkg["version"])
            if (key[0], key[1], extras, scope) in seen:
                continue
            seen.add((key[0], key[1], extras, scope))
            if out.get(key) != "required":
                out[key] = scope
            nxt = list(pkg.get("dependencies", []))
            for extra in extras:
                nxt += pkg.get("optional-dependencies", {}).get(extra, [])
            stack += [(d, scope) for d in nxt]
    return out


def sbom(lock_path: Path, pyproject: Path) -> dict[str, Any]:
    lock = tomllib.loads(lock_path.read_text())
    proj = tomllib.loads(pyproject.read_text())["project"]
    pkgs = {(p["name"], p["version"]): p for p in lock["package"]}
    comps = []
    for (name, version), scope in sorted(closure(lock, proj["name"]).items()):
        p = pkgs[(name, version)]
        hashes = [p["sdist"]["hash"]] if "hash" in p.get("sdist", {}) else []
        hashes += [w["hash"] for w in p.get("wheels", []) if "hash" in w]
        purl = f"pkg:pypi/{norm(name)}@{version}"
        comps.append(
            {
                "type": "library",
                "bom-ref": purl,
                "name": name,
                "version": version,
                "purl": purl,
                "scope": scope,
                "hashes": [{"alg": "SHA-256", "content": h.split(":", 1)[1]} for h in sorted(set(hashes))],
            }
        )
    purl = f"pkg:pypi/{norm(proj['name'])}@{proj['version']}"
    body: dict[str, Any] = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "bom-ref": purl,
                "name": proj["name"],
                "version": proj["version"],
                "purl": purl,
            },
            "tools": {"components": [{"type": "application", "name": "scripts/release_check.py"}]},
            "properties": [{"name": "dre:source", "value": "uv.lock runtime closure; dev groups excluded"}],
        },
        "components": comps,
    }
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    body["serialNumber"] = f"urn:uuid:{uuid.UUID(digest[:32])}"
    return body


def check_against(bom: dict[str, Any], requirements: str) -> str:
    """Compare SBOM components with ``uv export --all-extras`` output; empty string when equal."""
    exported = set()
    for line in requirements.splitlines():
        m = re.match(r"^([A-Za-z0-9._-]+)==([^\s;\\]+)", line.strip())
        if m:
            exported.add((norm(m.group(1)), m.group(2)))
    ours = {(norm(c["name"]), c["version"]) for c in bom["components"]}
    if ours == exported:
        return ""
    return f"only in SBOM {sorted(ours - exported)}, only in export {sorted(exported - ours)}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Release mechanics without publishing (REQ-GOV-008)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify")
    v.add_argument("dist_a", type=Path)
    v.add_argument("dist_b", type=Path)
    s = sub.add_parser("sbom")
    s.add_argument("--out", type=Path, required=True)
    s.add_argument("--lock", type=Path, default=REPO / "uv.lock")
    s.add_argument("--check-against", type=Path, help="`uv export` requirements: names must match exactly")
    for p in (v, s):
        p.add_argument("--pyproject", type=Path, default=REPO / "pyproject.toml")
    args = ap.parse_args(argv)
    if args.cmd == "verify":
        errors = verify(args.dist_a, args.dist_b, args.pyproject)
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        if not errors:
            print((args.dist_a / "SHA256SUMS").read_text(), end="")
            print("release artifacts OK: reproducible, metadata consistent, contents clean")
        return 1 if errors else 0
    bom = sbom(args.lock, args.pyproject)
    args.out.write_text(json.dumps(bom, indent=2, sort_keys=True) + "\n")
    if args.check_against:
        diff = check_against(bom, args.check_against.read_text())
        if diff:
            print(f"ERROR: SBOM and uv export disagree: {diff}", file=sys.stderr)
            return 1
    req = sum(c["scope"] == "required" for c in bom["components"])
    print(f"SBOM: {len(bom['components'])} components ({req} required) -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
