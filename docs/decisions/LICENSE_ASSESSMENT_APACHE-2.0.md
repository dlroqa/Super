# Dependency-license compatibility assessment: Apache License 2.0 (candidate)

Status: **assessment only, no license selected or applied.** The repository owner decides
(REQ-GOV-007, BLOCKED). This document is engineering input, not legal advice.

Date: 2026-12-05. Source of the dependency set: `uv export --frozen --no-dev` on `uv.lock`
(46 runtime distributions, including platform-conditional ones). Licenses come from each
distribution's installed metadata (`License-Expression`, `License`, classifiers) or from
PyPI's JSON metadata for the two platform-conditional packages not installed on Linux.

## Question

If DRE-MCP's own code were released under Apache-2.0, can the package, the wheel/sdist and
the container image be distributed together with their runtime dependencies without license
conflict?

## Summary

**No incompatibility found for the Python runtime dependency closure.** Every runtime
dependency is under a permissive license (MIT, MIT-0, BSD-3-Clause, Apache-2.0, PSF-2.0) or
under MPL-2.0 (file-level weak copyleft; `certifi`, used unmodified). None is GPL/AGPL/LGPL.
Three items need attention before a release, none of which blocks Apache-2.0:

1. **SearXNG is AGPL-3.0**, but DRE does not import, link, bundle or modify it. It is a
   separate service the operator runs (our `compose.yaml` references the upstream image by
   digest and mounts a settings file). Operators who *modify* SearXNG and expose it over a
   network take on AGPL source obligations for SearXNG itself. Our compose binds it to the
   private compose network only.
2. **Container image**: the `python:*-slim` base image contains Debian packages under various
   licenses, including GPL-licensed system components. Distributing the image (not just the
   wheel) means providing those packages' license texts/source offers as Debian does; this is
   the normal state for Debian-based images and is independent of the license chosen for DRE.
3. **Attribution files**: Apache-2.0 requires a `NOTICE` file to be propagated when a
   dependency ships one. Before a release, collect dependency `LICENSE`/`NOTICE` files into the
   wheel/image (e.g. a generated `THIRD_PARTY_NOTICES`), and add a `NOTICE` for DRE itself if the
   owner wants one.

## Runtime dependencies (Python)

| License | Distributions |
|---|---|
| MIT | annotated-types, anyio, attrs, charset-normalizer, h11, jsonschema, jsonschema-specifications, mcp, mcp-types, pydantic, pydantic-core, pyjwt, pytz, pyyaml, referencing, rpds-py, truststore, typing-inspection, tzlocal, urllib3 |
| MIT-0 | cffi |
| BSD-3-Clause | click, dateparser, httpcore, httpcore2, httpx, httpx2, httpx2-jsfetch (emscripten only), idna, lxml, pycparser, python-dateutil, sse-starlette, starlette, uvicorn |
| Apache-2.0 | courlan, htmldate, opentelemetry-api, python-multipart, trafilatura, tzdata |
| Apache-2.0 OR BSD-3-Clause | cryptography |
| Apache-2.0 AND CNRI-Python | regex |
| PSF-2.0 | typing-extensions, pywin32 (Windows only) |
| MPL-2.0 | certifi |

Notes:

* **Trafilatura** is Apache-2.0 from 1.8.0 onwards (earlier releases were GPL-3.0+); the lock
  pins 2.4.0. Keep the lower bound `>=2.0` so a GPL release can never be resolved.
* **lxml** bundles libxml2/libxslt (MIT) in its wheels.
* **MPL-2.0 (certifi)**: compatible with Apache-2.0 distribution when unmodified; modifications
  to its files would have to stay under MPL-2.0.
* **CNRI-Python (regex)**: permissive; requires retaining its notice.

## Optional / non-runtime groups

| Group | Package | License | Shipped in wheel/image? |
|---|---|---|---|
| dev | pytest, pytest-timeout, ruff, mypy, types-PyYAML | MIT / Apache-2.0 | No |
| security | pip-audit, bandit | Apache-2.0 | No |
| bench | tiktoken | MIT | No (benchmarks only; downloads BPE files at runtime) |

## Planned optional Phase 5 dependencies (not installed)

| Project | License (PyPI metadata, 2026-12-05) | Note |
|---|---|---|
| Crawl4AI | Apache-2.0 | Pulls a browser (Playwright/Chromium: Apache-2.0/BSD) and many transitive deps; re-assess when added |
| LLMLingua | MIT | Model weights have their own licenses; assess the specific checkpoint before enabling |
| ONNX Runtime | MIT | — |
| Valkey | BSD-3-Clause | Separate service, not linked |

## Recommendation

Apache-2.0 is compatible with the current dependency set. If the owner chooses it: add
`LICENSE` (Apache-2.0 text) and optionally `NOTICE`; set `license = "Apache-2.0"` and
`license-files` in `pyproject.toml`; generate third-party notices for the wheel and the image;
re-run this assessment in CI whenever `uv.lock` changes (e.g. `pip-licenses` in the `security`
job with an allow-list), so that a copyleft dependency cannot be introduced silently.
