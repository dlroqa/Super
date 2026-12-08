"""Documentation and status consistency checks (README_GOVERNANCE, DOC-001..010).

    python scripts/check_docs.py          # check (CI)
    python scripts/check_docs.py --write  # regenerate generated README sections

Checks:
  * required README sections exist
  * generated tool-input section matches the live Pydantic contract (staleness)
  * Mermaid blocks in README / SYSTEM_ARCHITECTURE match docs/architecture/diagrams/*.mmd
  * README status table uses allowed values; VERIFIED only with recorded CI runs
  * performance numbers in the Benchmarks section cite a report
  * config YAML and json/yaml code blocks in docs parse
  * architecture invariant: core modules never import transports, the CLI or the MCP SDK
  * CLAUDE.md and AGENTS.md are synchronized; documented CLI commands exist
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dre.cli.main import build_parser  # noqa: E402
from dre.contracts.models import ResearchRequest  # noqa: E402

README = ROOT / "README.md"
REQUIRED_SECTIONS = [
    "Development status",
    "Objectives",
    "Architectural principles",
    "System diagram",
    "Traditional vs DRE workflow",
    "Capabilities and interfaces",
    "System requirements",
    "Installation",
    "Quick start",
    "Python SDK",
    "MCP (official SDK client over stdio)",
    "REST",
    "Provider configuration",
    "Profiles and budgets",
    "Cache and retrieval policies",
    "Security",
    "Benchmarks",
    "GitHub Actions",
    "Repository structure",
    "Roadmap",
    "Known limitations",
    "Contributing",
    "License and acknowledgments",
]
README_STATUSES = {
    "PLANNED",
    "IN DEVELOPMENT",
    "IMPLEMENTED",
    "VERIFIED",
    "EXPERIMENTAL",
    "BLOCKED",
    "DEPRECATED",
}
CORE_PACKAGES = [
    "contracts",
    "config",
    "orchestration",
    "query",
    "budget",
    "providers",
    "retrieval",
    "ranking",
    "evidence",
    "compression",
    "cache",
    "security",
    "telemetry",
]
GEN_START, GEN_END = "<!-- GENERATED:TOOL-INPUT:START -->", "<!-- GENERATED:TOOL-INPUT:END -->"


def tool_input_table() -> str:
    schema = ResearchRequest.model_json_schema()
    req = set(schema.get("required", []))
    rows = ["| Field | Type | Required | Default | Constraints |", "|---|---|---|---|---|"]
    for name, prop in schema["properties"].items():
        options = prop.get("anyOf", [prop])
        types, cons = [], []
        for o in options:
            t = o.get("type", "")
            if "enum" in o:
                t = " \\| ".join(f"`{v}`" for v in o["enum"])
            elif t == "array":
                items = o.get("items", {})
                t = f"array of {items.get('type', 'any')}"
                if "maxLength" in items:
                    cons.append(f"item max len {items['maxLength']}")
            types.append(t)
            for key, label in (
                ("minLength", "min len"),
                ("maxLength", "max len"),
                ("minimum", "min"),
                ("maximum", "max"),
                ("maxItems", "max items"),
                ("pattern", "pattern"),
            ):
                if key in o:
                    val = o[key] if key != "pattern" else f"`{o[key]}`"
                    cons.append(f"{label} {val}")
        default = "-" if name in req else f"`{json.dumps(prop.get('default'))}`"
        rows.append(
            f"| `{name}` | {' or '.join(t for t in types if t)} | {'yes' if name in req else 'no'} | "
            f"{default} | {'; '.join(cons) or '-'} |"
        )
    rows.append("")
    rows.append(
        "Unknown fields are rejected. Generated from `dre.contracts.ResearchRequest` by "
        "`scripts/check_docs.py --write`."
    )
    return "\n".join(rows)


def replace_generated(text: str, body: str) -> str:
    start, end = text.index(GEN_START) + len(GEN_START), text.index(GEN_END)
    return text[:start] + "\n" + body + "\n" + text[end:]


def mermaid_blocks(text: str) -> list[str]:
    return [m.group(1).strip() for m in re.finditer(r"```mermaid\n(.*?)```", text, re.S)]


def section(text: str, title: str) -> str:
    m = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


# Claims that contradict recorded evidence. Keyed by the ci_runs entry that makes them stale.
STALE_CLAIMS: dict[str, list[str]] = {
    "live-integration": [
        r"not (yet )?(been )?verified in CI",
        r"live (access|operation) (is )?unverified",
        r"live access unverified",
    ],
    "benchmarks": [r"benchmarks cover fixtures only", r"measured on fixtures only"],
    "lint": [r"CI evidence pending first run", r"Nothing is marked VERIFIED until CI runs are recorded"],
}
STALE_SCOPE = [
    "README.md",
    "docs/specifications/IMPLEMENTATION_PLAN.md",
    "docs/specifications/KNOWN_LIMITATIONS.md",
    "docs/benchmarks/README.md",
]


def stale_claims(texts: dict[str, str], ci_runs: dict[str, str]) -> list[str]:
    """Report statements that say evidence is missing when a CI run for it is recorded."""
    errs = []
    for job, patterns in STALE_CLAIMS.items():
        if not ci_runs.get(job):
            continue
        for name, body in texts.items():
            flat = " ".join(body.split())
            for pat in patterns:
                if re.search(pat, flat, re.I):
                    errs.append(f"{name}: stale claim /{pat}/ although a {job} run is recorded")
    return errs


def _dist_name(spec: str) -> str:
    return re.split(r"[<>=!~\[ ;]", spec.strip(), maxsplit=1)[0].lower().replace("_", "-")


def dependency_record_errors() -> list[str]:
    """REQ-GOV-011: every runtime and optional dependency has a row with a license in ADR-0003."""
    import tomllib

    meta = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    names = {_dist_name(d) for d in meta.get("dependencies", [])}
    for group in meta.get("optional-dependencies", {}).values():
        names |= {_dist_name(d) for d in group}
    adr = (ROOT / "docs/decisions/ADR-0003-dependencies.md").read_text(encoding="utf-8")
    rows: dict[str, str] = {}
    for line in adr.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 5 and cells[0] not in ("Dependency", "") and not set(cells[0]) <= {"-"}:
            for part in re.split(r"[ /]+", re.sub(r"\(.*?\)", "", cells[0]).lower()):
                if part:
                    rows[part] = cells[2]
    errs = []
    for n in sorted(names):
        lic = rows.get(n)
        if lic is None:
            errs.append(f"dependency {n} has no evaluation row in ADR-0003 (REQ-GOV-011)")
        elif lic in ("", "-", "?"):
            errs.append(f"dependency {n} has no license recorded in ADR-0003 (REQ-GOV-011)")
    return errs


# README_GOVERNANCE "PR checklist" items, each matched case-insensitively in the template
PR_CHECKLIST = (
    "requirement",
    "invariant",
    "tests",
    "readme",
    "diagram",
    "example",
    "status",
    "traceability",
    "limitation",
    "github actions",
)
DEPENDABOT_ECOSYSTEMS = ("uv", "github-actions", "docker")


def dependency_automation_errors() -> list[str]:
    """REQ-GOV-003: Dependabot covers every ecosystem the repository ships; PR checklist complete."""
    errs = []
    bot = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text(encoding="utf-8")) or {}
    have = {u.get("package-ecosystem") for u in bot.get("updates", [])}
    errs += [
        f"dependabot.yml does not cover {e} (REQ-GOV-003)" for e in DEPENDABOT_ECOSYSTEMS if e not in have
    ]
    tpl = (ROOT / ".github/pull_request_template.md").read_text(encoding="utf-8").lower()
    errs += [f"PR template checklist lacks '{i}' (REQ-GOV-003)" for i in PR_CHECKLIST if i not in tpl]
    return errs


# REQ-GOV-001/GOV-008, V05-RC §23-§24: the release workflow must stay validation-only. These
# constructs would let it publish, upload, tag, deploy or use credentials.
RELEASE_FORBIDDEN = (
    "upload-artifact",
    "upload-release-asset",
    "action-gh-release",
    "gh release",
    "pypa/gh-action-pypi-publish",
    "twine",
    "uv publish",
    "docker push",
    "docker/login-action",
    "docker/build-push-action",
    "git push",
    "git tag",
    "secrets.",
    "id-token: write",
    "contents: write",
    "packages: write",
    "attestations: write",
)


def release_workflow_errors(text: str | None = None) -> list[str]:
    """The release workflow builds and verifies only: read-only token, no publishing path."""
    if text is None:
        text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    body = "\n".join(ln.split("#", 1)[0] for ln in text.splitlines())  # ignore comments
    found = [f for f in RELEASE_FORBIDDEN if f in body]
    errs = [f"release.yml contains '{f}': it must stay validation-only" for f in found]
    if "permissions:\n  contents: read" not in body:
        errs.append("release.yml must declare top-level 'permissions: contents: read'")
    if "persist-credentials: false" not in body:
        errs.append("release.yml checkout must not persist credentials")
    return errs


def check(write: bool) -> list[str]:
    errs: list[str] = []
    text = README.read_text(encoding="utf-8")

    headings = set(re.findall(r"^#{2,3} (.+)$", text, re.M))
    errs += [f"README missing section: {s}" for s in REQUIRED_SECTIONS if s not in headings]

    generated = replace_generated(text, tool_input_table())
    if generated != text:
        if write:
            README.write_text(generated, encoding="utf-8")
            text = generated
        else:
            errs.append("README generated tool-input section is stale (run scripts/check_docs.py --write)")

    diagrams = {
        p.stem: p.read_text(encoding="utf-8").strip()
        for p in (ROOT / "docs/architecture/diagrams").glob("*.mmd")
    }
    if mermaid_blocks(text) != [diagrams.get("system")]:
        errs.append("README mermaid block differs from docs/architecture/diagrams/system.mmd")
    arch = (ROOT / "docs/architecture/SYSTEM_ARCHITECTURE.md").read_text(encoding="utf-8")
    for block in mermaid_blocks(arch):
        if block not in diagrams.values():
            errs.append("SYSTEM_ARCHITECTURE.md contains a mermaid block not matching any .mmd source")

    trace = yaml.safe_load((ROOT / "docs/specifications/traceability.yaml").read_text(encoding="utf-8"))
    has_runs = bool(trace.get("ci_runs"))
    errs += stale_claims(
        {n: (ROOT / n).read_text(encoding="utf-8") for n in STALE_SCOPE if (ROOT / n).exists()},
        trace.get("ci_runs") or {},
    )
    status_tbl = text[text.index("<!-- STATUS-TABLE:START -->") : text.index("<!-- STATUS-TABLE:END -->")]
    for row in status_tbl.splitlines()[3:]:
        cells = [c.strip() for c in row.strip("|").split("|")]
        if len(cells) >= 2:
            if cells[1] not in README_STATUSES:
                errs.append(f"README status not allowed: {cells[1]!r}")
            if cells[1] == "VERIFIED" and not has_runs:
                errs.append(f"README claims VERIFIED without recorded CI runs: {cells[0]}")

    bench = section(text, "Benchmarks")
    for line in bench.splitlines():
        if re.search(r"\d+(\.\d+)?\s?(ms|%|x\b)", line) and not re.search(
            r"benchmarks/reports|actions/runs", line
        ):
            errs.append(f"performance figure without cited report: {line.strip()}")

    for y in [
        *sorted((ROOT / "config").glob("*.yaml")),
        ROOT / "compose.yaml",
        ROOT / "deploy/searxng/settings.yml",
    ]:
        try:
            yaml.safe_load(y.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errs.append(f"invalid YAML {y.relative_to(ROOT)}: {exc}")
    for md in [README, *(ROOT / "docs").rglob("*.md")]:
        body = md.read_text(encoding="utf-8")
        for lang, code in re.findall(r"```(json|yaml)\n(.*?)```", body, re.S):
            try:
                json.loads(code) if lang == "json" else yaml.safe_load(code)
            except (ValueError, yaml.YAMLError) as exc:
                errs.append(f"invalid {lang} block in {md.relative_to(ROOT)}: {exc}")
        for code in re.findall(r"```python\n(.*?)```", body, re.S):
            try:
                ast.parse(code)
            except SyntaxError as exc:
                errs.append(f"invalid python block in {md.relative_to(ROOT)}: {exc}")

    for pkg in CORE_PACKAGES:
        for f in (ROOT / "src/dre" / pkg).rglob("*.py"):
            for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                mods = []
                if isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    mods = [node.module]
                for m in mods:
                    if m.startswith(("dre.transports", "dre.cli", "mcp")):
                        errs.append(
                            f"core module {f.relative_to(ROOT)} imports adapter/MCP module {m} (INV-004)"
                        )

    errs += dependency_record_errors() + dependency_automation_errors()
    errs += release_workflow_errors()

    if (ROOT / "CLAUDE.md").read_text() != (ROOT / "AGENTS.md").read_text():
        errs.append("CLAUDE.md and AGENTS.md are not synchronized")

    sub = next(a for a in build_parser()._actions if a.dest == "command")
    commands = set(sub.choices)  # type: ignore[union-attr]
    for cmd in re.findall(r"(?:^|uv run |`)dre ([a-z][a-z-]*)", text, re.M):
        if cmd not in commands:
            errs.append(f"README references unknown CLI command: dre {cmd}")
    for t in re.findall(r"dre-mcp --transport ([a-z-]+)", text):
        if t not in ("stdio", "streamable-http"):
            errs.append(f"README references unknown transport {t}")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    errs = check(ap.parse_args().write)
    if errs:
        print("documentation check failed:\n  " + "\n  ".join(errs), file=sys.stderr)
        return 1
    print("documentation OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
