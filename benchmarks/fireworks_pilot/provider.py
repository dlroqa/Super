"""Fireworks.ai chat-completions client for the bounded benchmark (directive §3–§5, §7–§8, §21).

Guards, all enforced in code:

- **Environment:** refuses in any CI environment and anywhere but a GitHub Codespace (§21).
- **Destination:** a fixed HTTPS endpoint; redirects are disabled and any non-2xx or redirect
  response is an error. Nothing from tool output or the model can change the URL (§4).
- **Credential:** read from ``FIREWORKS_API_KEY`` at send time, sent only in the Authorization
  header to that endpoint, never stored, logged or returned; error text is scrubbed of it.
- **No retries:** one HTTP attempt per request (``retries=0`` transport); ambiguous outcomes are
  reported to the ledger, never retried (§8).
- **Bounds:** the request is serialized once, and the input bound is computed from exactly those
  bytes (see :func:`input_token_bound`).
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import httpx

ENDPOINT = "https://api.fireworks.ai/inference/v1/chat/completions"
_HOST = "api.fireworks.ai"
CI_VARS = (
    "CI",
    "GITHUB_ACTIONS",
    "GITLAB_CI",
    "BUILDKITE",
    "CIRCLECI",
    "JENKINS_URL",
    "TF_BUILD",
    "TEAMCITY_VERSION",
    "TRAVIS",
    "APPVEYOR",
    "BITBUCKET_BUILD_NUMBER",
    "CODEBUILD_BUILD_ID",
    "DRONE",
    "SEMAPHORE",
    "RUNNER_OS",
    "GITHUB_RUN_ID",
)
# Allowance for template text the provider adds around messages and tool definitions (Harmony
# system/developer headers, channel markers, TypeScript-style tool namespace). Fixed, generous.
FORMAT_OVERHEAD_TOKENS = 1024
PER_MESSAGE_OVERHEAD_TOKENS = 16


class PaidExecutionRefused(Exception):
    """Paid inference is not allowed here (CI, not a Codespace, missing credential)."""


class ProviderError(Exception):
    """The request failed. ``sent`` says whether it may have reached the provider."""

    def __init__(self, message: str, *, sent: bool, status: int | None = None) -> None:
        super().__init__(message)
        self.sent = sent
        self.status = status


def check_environment(env: Mapping[str, str] | None = None) -> None:
    env = os.environ if env is None else env
    hits = [v for v in CI_VARS if env.get(v)]
    if hits:
        raise PaidExecutionRefused(f"CI environment detected ({', '.join(hits)}): paid inference refused")
    if env.get("CODESPACES") != "true":
        raise PaidExecutionRefused("not running in a GitHub Codespace: paid inference refused")
    if not env.get("FIREWORKS_API_KEY"):
        raise PaidExecutionRefused(
            "FIREWORKS_API_KEY is not set. Add it as a GitHub Codespaces secret for this repository "
            "(GitHub > Settings > Codespaces > Secrets), then restart the Codespace."
        )


def input_token_bound(body: bytes, n_messages: int) -> int:
    """Conservative bound on billable input tokens for this request: **checked, not guaranteed**.

    Corrective directive §14: the argument below holds for a byte-level BPE tokenizer such as
    GPT-OSS's. The pilot ran GLM 5.3 Flash, whose tokenizer is not documented, and the allowance
    for provider-added context (system header, tool-schema rendering) is an assumption. The bound
    held on every response so far (prompt tokens at most 0.26 x the bound), and a response that
    exceeds it halts paid execution, but it is not a universal guarantee.

    GPT-OSS uses a byte-level BPE (``o200k_harmony``): every token encodes at least one byte, so
    the rendered prompt has at most as many tokens as it has UTF-8 bytes. Every message text, tool
    name, description and schema reaches the prompt from the serialized request body, whose JSON
    adds quotes, keys and escapes around them, so the body's byte length bounds the content.
    Template text the provider adds (system header, channel markers, the tool namespace) is
    covered by a fixed allowance plus a per-message allowance. Each response is checked against
    this bound, and a violation halts paid execution (ledger).
    """
    return len(body) + FORMAT_OVERHEAD_TOKENS + PER_MESSAGE_OVERHEAD_TOKENS * n_messages


def estimate_tokens(text: str) -> tuple[int, str]:
    """Token estimate for secondary session limits (ESTIMATED; not a bound)."""
    try:
        import tiktoken

        return len(
            tiktoken.get_encoding("o200k_harmony").encode(text, disallowed_special=())
        ), "o200k_harmony"
    except Exception:  # optional bench dependency missing: fall back to a rough estimate
        return max(1, len(text.encode("utf-8")) // 3), "bytes/3"


def scrub(text: str, env: Mapping[str, str] | None = None) -> str:
    key = (os.environ if env is None else env).get("FIREWORKS_API_KEY") or ""
    if key:
        text = text.replace(key, "<redacted>")
    return text


@dataclass
class Completion:
    message: dict[str, Any]
    finish_reason: str | None
    usage: dict[str, Any] | None
    model: str | None
    request_id: str | None
    latency_ms: float


class FireworksClient:
    def __init__(self, *, timeout_s: float = 120.0, transport: httpx.BaseTransport | None = None) -> None:
        self._client = httpx.Client(
            follow_redirects=False,
            timeout=httpx.Timeout(timeout_s, connect=15.0),
            transport=transport or httpx.HTTPTransport(retries=0),
            trust_env=False,  # no proxies or netrc from the environment
        )

    @staticmethod
    def serialize(payload: dict[str, Any]) -> bytes:
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    def send(self, body: bytes, env: Mapping[str, str] | None = None) -> Completion:
        env = os.environ if env is None else env
        check_environment(env)
        headers = {
            "Authorization": "Bearer " + env["FIREWORKS_API_KEY"],
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        t0 = time.perf_counter()
        try:
            r = self._client.post(ENDPOINT, content=body, headers=headers)
        except httpx.ConnectError as exc:  # TCP/TLS not established: nothing was processed
            raise ProviderError(scrub(f"connect failed: {type(exc).__name__}", env), sent=False) from None
        except httpx.HTTPError as exc:  # timeout or protocol error after sending: ambiguous
            raise ProviderError(scrub(f"transport error: {type(exc).__name__}", env), sent=True) from None
        latency = (time.perf_counter() - t0) * 1000
        if r.url.host != _HOST or r.url.scheme != "https":
            raise ProviderError("response from an unexpected destination", sent=True)
        if r.is_redirect or not r.is_success:
            detail = scrub(r.text[:300], env)
            raise ProviderError(f"HTTP {r.status_code}: {detail}", sent=True, status=r.status_code)
        try:
            data = r.json()
            choice = data["choices"][0]
            msg = choice["message"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise ProviderError("malformed response body", sent=True, status=r.status_code) from None
        return Completion(
            message=msg,
            finish_reason=choice.get("finish_reason"),
            usage=data.get("usage"),
            model=data.get("model"),
            request_id=data.get("id") or r.headers.get("x-request-id"),
            latency_ms=round(latency, 1),
        )

    def close(self) -> None:
        self._client.close()


def parse_usage(usage: dict[str, Any] | None) -> tuple[int, int, int, int | None]:
    """(prompt, cached, completion, reasoning) or raise ValueError when missing or malformed."""
    if not isinstance(usage, dict):
        raise ValueError("usage missing")
    prompt, completion = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if not isinstance(prompt, int) or not isinstance(completion, int):
        raise ValueError("usage prompt_tokens/completion_tokens missing")
    ptd = usage.get("prompt_tokens_details") or {}
    ctd = usage.get("completion_tokens_details") or {}
    cached = ptd.get("cached_tokens") if isinstance(ptd, dict) else None
    reasoning = ctd.get("reasoning_tokens") if isinstance(ctd, dict) else None
    cached = cached if isinstance(cached, int) else 0
    reasoning = reasoning if isinstance(reasoning, int) else None
    total = usage.get("total_tokens")
    if isinstance(total, int) and total != prompt + completion:
        # more would mean tokens billed outside completion_tokens (e.g. reasoning): unaccounted
        raise ValueError(f"usage total_tokens {total} != prompt + completion {prompt + completion}")
    return prompt, cached, completion, reasoning
