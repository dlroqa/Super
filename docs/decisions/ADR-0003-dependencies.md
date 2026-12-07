# ADR-0003: Dependency evaluation

Kind: architecture decision. Status: accepted (2026-12-05). Versions verified on PyPI on 2026-12-05.

| Dependency | Version | License | Use | Decision |
|---|---|---|---|---|
| mcp (official Python SDK) | 2.3.0 | MIT | MCP stdio + Streamable HTTP | Adopted (required by spec) |
| trafilatura | 2.4.0 | Apache-2.0 | Static main-content extraction | Adopted; given pre-downloaded content only; bounds via its config (2.x removed the `max_tree_size` kwarg) |
| httpx / httpcore | 0.29.0 / 1.0.9 | BSD-3-Clause | HTTP client; network-backend hook for SSRF guard | Adopted |
| pydantic | 2.14.x | MIT | Contracts and config validation | Adopted |
| anyio | 4.16.x | MIT | Structured concurrency, cancellation, deadlines | Adopted |
| starlette / uvicorn | 1.10 / 0.55 | BSD-3-Clause | REST app and ASGI server (already required by the MCP SDK) | Adopted; FastAPI not needed |
| PyYAML | 6.0.x | MIT | Config files (`safe_load` only) | Adopted |
| rank-bm25 | 0.2.2 | Apache-2.0 | BM25 | **Not adopted**: unmaintained since 2022 and trivial; a ~40-line deterministic implementation is used |
| SearXNG | container 2026.12.4 (pinned digest) | AGPL-3.0 (separate service) | Initial search provider | Adopted as an external service; not linked into DRE |
| Crawl4AI | - | Apache-2.0 | Optional browser fallback | Deferred to Phase 5 (heavy: Playwright + browsers) |
| LLMLingua-2 | - | MIT | Optional compression | Deferred to Phase 5; off by default; would require model downloads |
| Valkey | - | BSD-3-Clause | Optional L2 cache | Deferred; no mandatory distributed services |
| ONNX Runtime | - | MIT | Optional CPU semantic models | Deferred to Phase 5 |
| PyJWT (+ cryptography) | 2.15.x / 51.x | MIT / Apache-2.0 or BSD-3-Clause | OAuth access-token validation (JWS, JWKS), used only when `DRE_OAUTH_CONFIG` is set | Adopted; already a hard dependency of the MCP SDK, so no new package ([ADR-0027](ADR-0027-oauth-resource-server.md)) |
| pypdf | 6.21.x | BSD-3-Clause | Optional `pdf` extra: PDF text layer, parsed only in isolated workers | Adopted as an optional extra; evaluated against pdfminer.six, pypdfium2 and PyMuPDF in [ADR-0022](ADR-0022-pdf-extraction.md) |
| UTCP code-mode | - | MPL-2.0 | Optional | Not adopted: must not replace fixed orchestration (INV-017) |

Transitive cost: the runtime lock resolves 85 packages (including dev/security groups); trafilatura
brings lxml, htmldate, justext, courlan and urllib3. No GPU or model weights are installed.

Addendum 2026-12-05: optional dependency group `bench` = `tiktoken>=0.12` (MIT, OpenAI). It is used only
by benchmarks and live measurements, to calibrate the bytes/3 token estimate against real BPE
counts. It is never imported by `src/dre`, never shipped in the wheel or image, and downloads its
BPE files from a public URL on first use. The lock now resolves 86 packages. Runtime license
compatibility is assessed in [LICENSE_ASSESSMENT_APACHE-2.0.md](LICENSE_ASSESSMENT_APACHE-2.0.md).
