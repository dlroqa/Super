# Acceptance criteria

A requirement is VERIFIED only when: real implementation exists, behaviour matches, tests exist and
pass in the applicable GitHub Actions job, security is addressed, README/docs/limitations are current
and the traceability matrix records the passing run.

## v0.1 (day-one MVP) gate

| # | Criterion | Evidence |
|---|---|---|
| A1 | A real MCP client (official SDK) lists exactly one tool `dre_web_research` over stdio and Streamable HTTP | `tests/mcp_compliance/test_mcp_transports.py` in `ci / mcp-compliance` |
| A2 | Calling it with an objective returns a schema-valid evidence packet with sources and provenance from the deterministic backend | same + `tests/integration/test_engine_fixture.py` |
| A3 | Unknown/invalid arguments are rejected with explicit errors | `tests/mcp_compliance/test_mcp_inprocess.py`, `tests/unit/test_contracts.py` |
| A4 | Whole serialized result fits the evidence allowance | `test_whole_result_within_token_budget` |
| A5 | SSRF protections block private/metadata/rebinding/redirect cases | `tests/security/test_ssrf.py` in `ci / security` |
| A6 | REST, CLI and SDK share the same contract | `tests/integration/test_rest.py`, `test_cli.py` |
| A7 | Wheel installs and runs from a clean environment; container builds, runs non-root and refuses insecure remote binding | `ci / build`, `ci / container` |
| A8 | Documentation checks pass (lint, links, Mermaid render, consistency, README examples) | `documentation` workflow |
| A9 | Live provider access verified separately before claiming live operation | `live-integration` workflow (manual) |

## Fixture targets (MASTER "Targets", not claims)

Exact duplicate-query elimination 100%, critical numeric preservation 100%, zero private-network
requests and zero cross-tenant leaks on tests, evidence recall >= 95% and citation correctness >= 98%
on the fixture benchmark, ordinary tool calls per research need = 1, internal primary LLM calls = 0.
