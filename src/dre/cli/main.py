"""``dre`` command line: research, serve (REST) and schema.

Exit codes: 0 packet returned (any status except FAILED), 1 FAILED, 2 invalid input or
configuration, 130 interrupted.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

import anyio
from pydantic import ValidationError

from dre import __version__
from dre.config.settings import load_settings
from dre.contracts.compact import render
from dre.contracts.models import (
    EvidencePacket,
    ResearchRequest,
    ResearchStatus,
    tool_input_schema,
    tool_output_schema,
)
from dre.isolation.pool import IsolationUnavailable
from dre.orchestration.factory import BACKENDS, create_engine
from dre.providers.base import ProviderError
from dre.security.browser import BrowserAdmissionError
from dre.telemetry import configure_logging


def _common_backend_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--backend", choices=BACKENDS, default=None, help="search backend (default from config)")
    p.add_argument("--fixture-dir", default=None, help="corpus directory for --backend fixture")
    p.add_argument("--no-cache", action="store_true", help="disable the persistent cache for this run")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dre", description="DRE deterministic research engine")
    parser.add_argument("--version", action="version", version=f"dre {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    r = sub.add_parser("research", help="run one research request and print the evidence packet")
    r.add_argument("objective")
    r.add_argument(
        "--query", "-q", action="append", dest="queries", help="explicit query (repeatable, max 6)"
    )
    r.add_argument("--fact", "-f", action="append", dest="required_facts", help="required fact (repeatable)")
    r.add_argument("--mode", choices=["auto", "quick", "standard", "deep"], default="auto")
    r.add_argument("--freshness", choices=["any", "day", "week", "month", "year"], default="any")
    r.add_argument("--max-evidence-tokens", type=int, default=None)
    r.add_argument("--language", default=None)
    r.add_argument("--region", default=None)
    r.add_argument("--format", choices=["json", "text"], default="json")
    r.add_argument(
        "--representation",
        choices=["full", "compact"],
        default=None,
        help="JSON form: canonical packet (full) or dre-compact/1 projection (default: config; ADR-0015)",
    )
    _common_backend_args(r)

    s = sub.add_parser("serve", help="serve the REST API (POST /api/v1/research)")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8780)
    _common_backend_args(s)

    sub.add_parser("schema", help="print the public tool input/output JSON schemas")
    sub.add_parser(
        "token",
        help="generate a random client token (256 bits) and the SHA-256 to register in DRE_CLIENTS_FILE",
    )
    v = sub.add_parser(
        "audit-verify",
        help="check a chained audit log (DRE_AUDIT_CHAIN=1) with the same DRE_AUDIT_KEY; files oldest first",
    )
    v.add_argument("files", nargs="+")
    return parser


def render_text(packet: EvidencePacket) -> str:
    lines = [f"status: {packet.status.value}  (request {packet.request_id})"]
    src = {s.id: s for s in packet.sources}
    for e in packet.evidence:
        s = src[e.source_id]
        flag = " [snippet]" if e.snippet_only else (" [compressed]" if e.compressed else "")
        lines.append(f"\n[{e.id}] {s.title or s.url}{flag}\n  {s.url}\n  {e.passage}")
    if packet.coverage.unresolved_facts:
        lines.append("\nunresolved facts: " + "; ".join(packet.coverage.unresolved_facts))
    if packet.limitations:
        lines.append("\nlimitations:\n  - " + "\n  - ".join(packet.limitations))
    m = packet.metrics
    lines.append(
        f"\nmetrics: queries={m.queries_executed} fetched={m.pages_fetched} cache_hits={m.cache_hits} "
        f"tokens~{m.evidence_tokens} elapsed={m.elapsed_ms}ms"
    )
    return "\n".join(lines)


def _cmd_research(args: argparse.Namespace) -> int:
    fields: dict[str, Any] = {
        "objective": args.objective,
        "mode": args.mode,
        "freshness": args.freshness,
    }
    for name in ("queries", "required_facts", "max_evidence_tokens", "language", "region"):
        value = getattr(args, name)
        if value is not None:
            fields[name] = value
    try:
        req = ResearchRequest.model_validate(fields)
    except ValidationError as exc:
        print(f"invalid request: {exc}", file=sys.stderr)
        return 2
    settings = load_settings()
    configure_logging(settings.defaults.telemetry.log_level)

    async def run() -> EvidencePacket:
        async with create_engine(settings, backend=args.backend, fixture_dir=args.fixture_dir) as engine:
            return await engine.research(req)

    packet = anyio.run(run)
    if args.format == "json":
        rep = args.representation or settings.defaults.representation.default
        rendered = render(packet, rep)
        if rendered.fallback_reason:
            print(f"compact projection rejected: {rendered.fallback_reason}", file=sys.stderr)
        print(rendered.text)
    else:
        print(render_text(packet))
    return 1 if packet.status is ResearchStatus.FAILED else 0


def _cmd_serve(args: argparse.Namespace) -> int:
    from dre.transports.access import ClientRegistry, Limits, configure_audit
    from dre.transports.http_security import check_bind, serve_http
    from dre.transports.rest import build_rest_app

    settings = load_settings()
    configure_logging(settings.defaults.telemetry.log_level)
    configure_audit()
    http = settings.security.http
    registry = ClientRegistry.from_env(Limits(**http.client_limits.model_dump()))
    check_bind(args.host, registry, require_token_for_remote=http.require_token_for_remote_bind)
    engine = create_engine(settings, backend=args.backend, fixture_dir=args.fixture_dir)
    from dre.transports.shared_limits import access_from_env

    access = access_from_env(
        max_total=http.max_concurrent_total, max_deadline_s=settings.budgets.admin_ceilings.max_deadline_s
    )
    app = build_rest_app(
        engine,
        host=args.host,
        registry=registry,
        access=access,
        max_body=http.max_request_body_bytes,
        max_concurrent=http.max_concurrent_total,
    )

    async def run() -> None:
        try:
            await serve_http(app, host=args.host, port=args.port, lifespan="off")
        finally:
            with anyio.CancelScope(shield=True):
                await engine.aclose()
                await access.aclose()

    anyio.run(run)
    return 0


def _cmd_token() -> int:
    """Print a new token and its SHA-256. The token goes to the client; only the hash is stored."""
    import hashlib
    import secrets

    token = secrets.token_urlsafe(32)
    print(json.dumps({"token": token, "token_sha256": hashlib.sha256(token.encode()).hexdigest()}))
    return 0


def _cmd_audit_verify(files: list[str]) -> int:
    from dre.transports.access import verify_audit_chain

    key = os.environ.get("DRE_AUDIT_KEY", "").strip()
    if len(key) < 16:
        raise ValueError("set DRE_AUDIT_KEY to the key the audit log was written with")
    lines: list[str] = []
    for f in files:
        with open(f, encoding="utf-8") as fh:
            lines.extend(fh.read().splitlines())
    result = verify_audit_chain(lines, key)
    print(json.dumps(result))
    return 0 if result["ok"] else 1


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if getattr(args, "no_cache", False):
        os.environ["DRE_CACHE_ENABLED"] = "0"
    try:
        if args.command == "research":
            code = _cmd_research(args)
        elif args.command == "serve":
            code = _cmd_serve(args)
        elif args.command == "token":
            code = _cmd_token()
        elif args.command == "audit-verify":
            code = _cmd_audit_verify(args.files)
        else:
            print(json.dumps({"input": tool_input_schema(), "output": tool_output_schema()}, indent=2))
            code = 0
    except (ProviderError, FileNotFoundError, ValueError, IsolationUnavailable, BrowserAdmissionError) as exc:
        # IsolationUnavailable: strict refused on this host; BrowserAdmissionError: browser
        # rendering refused (REQ-SEC-005). Both fail closed, without a traceback.
        print(f"error: {exc}", file=sys.stderr)
        code = 2
    except KeyboardInterrupt:
        code = 130
    sys.exit(code)


if __name__ == "__main__":
    main()
