"""REST adapter: ``POST /api/v1/research`` (thin; same core contract as MCP/SDK/CLI)."""

from __future__ import annotations

import json
import time
from typing import Any

import anyio
from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from dre import __version__
from dre.contracts.models import ResearchRequest, tool_input_schema, tool_output_schema
from dre.orchestration.engine import ResearchEngine
from dre.transports.access import (
    LOCAL,
    AccessController,
    Client,
    ClientAuthMiddleware,
    ClientRegistry,
    Limits,
    audit,
    objective_fingerprint,
    token_digest,
)
from dre.transports.delivery import archive_from_settings, deliver, resolve_representation
from dre.transports.http_security import HostCheckMiddleware, default_allowed_hosts
from dre.transports.shared_limits import SharedAccessController

DEFAULT_MAX_CONCURRENT = 8


def _reason(text: str) -> str:
    """Access-decision text as a metric label ("rate limit exceeded" -> "rate_limit_exceeded")."""
    return text.replace(" ", "_")


def build_rest_app(
    engine: ResearchEngine,
    *,
    host: str = "127.0.0.1",
    token: str | None = None,
    scope: str = "local",
    max_body: int = 65536,
    max_concurrent: int = DEFAULT_MAX_CONCURRENT,
    registry: ClientRegistry | None = None,
    access: AccessController | SharedAccessController | None = None,
) -> Any:
    limiter = anyio.Semaphore(max_concurrent)  # global, across clients
    if registry is None:
        registry = ClientRegistry([Client("shared", token_digest(token), Limits())] if token else [])
    access = access or AccessController()
    archive = archive_from_settings(engine.settings)

    async def research(request: Request) -> Response:
        ctype = request.headers.get("content-type", "").split(";", 1)[0].strip().casefold()
        if ctype != "application/json":
            return JSONResponse({"error": "content-type must be application/json"}, status_code=415)
        body = b""
        async for chunk in request.stream():
            body += chunk
            if len(body) > max_body:
                return JSONResponse({"error": "request body too large"}, status_code=413)
        try:
            payload = json.loads(body or b"null")
        except ValueError:
            return JSONResponse({"error": "invalid JSON"}, status_code=400)
        if not isinstance(payload, dict):
            return JSONResponse({"error": "body must be a JSON object"}, status_code=400)
        # ADR-0015: ?representation=full|compact (server default from config); not a body field,
        # so the shared research contract is unchanged
        try:
            rep = resolve_representation(request.query_params.get("representation"), engine.settings)
        except ValueError as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        try:
            req = ResearchRequest.model_validate(payload)
        except ValidationError as exc:
            errors = [
                {"loc": [str(x) for x in e.get("loc", ())], "msg": e.get("msg", "invalid")}
                for e in exc.errors()[:20]
            ]
            return JSONResponse({"error": "validation_error", "details": errors}, status_code=422)
        client: Client = request.scope.get("dre.client", LOCAL)
        if limiter.value == 0:
            audit("denied", client=client.id, transport="rest", reason="server busy")
            engine.metrics.add("dre.transport.denied", 1, {"transport": "rest", "reason": "server_busy"})
            return JSONResponse({"error": "server busy"}, status_code=429, headers={"retry-after": "1"})
        decision = await access.acquire_async(client)
        if not decision.ok:
            audit("denied", client=client.id, transport="rest", reason=decision.reason)
            engine.metrics.add(
                "dre.transport.denied", 1, {"transport": "rest", "reason": _reason(decision.reason)}
            )
            return JSONResponse(
                {"error": decision.reason},
                status_code=429,
                headers={"retry-after": str(decision.retry_after_s)},
            )
        t0 = time.monotonic()
        try:
            async with limiter:
                packet = await engine.research(req, scope=scope if client is LOCAL else client.scope)
        finally:
            await access.release_async(client, decision)
        audit(
            "research",
            client=client.id,
            transport="rest",
            request_id=packet.request_id,
            status=packet.status.value,
            duration_ms=round((time.monotonic() - t0) * 1000),
            objective_hmac=objective_fingerprint(req.objective),
            representation=rep,
        )
        rendered = deliver(
            packet,
            rep,
            scope=scope if client is LOCAL else client.scope,
            archive=archive,
            metrics=engine.metrics,
        )
        return Response(
            rendered.text,
            media_type="application/json",
            headers={"x-dre-representation": rendered.representation},
        )

    async def health(_: Request) -> Response:
        return JSONResponse({"status": "ok", "version": __version__, "backend": engine.provider.name})

    async def schema(_: Request) -> Response:
        return JSONResponse({"input": tool_input_schema(), "output": tool_output_schema()})

    app = Starlette(
        routes=[
            Route("/api/v1/research", research, methods=["POST"]),
            Route("/api/v1/schema", schema, methods=["GET"]),
            Route("/healthz", health, methods=["GET"]),
        ]
    )
    return HostCheckMiddleware(
        ClientAuthMiddleware(app, registry, transport="rest", exempt_paths=frozenset({"/healthz"})),
        default_allowed_hosts(host),
    )
