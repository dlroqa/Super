# ADR-0007: Pre-merge live-integration and benchmark runs (label-gated `pull_request`)

- Status: accepted (implementation detail of REQ-GOV-004; no security property weakened)
- Date: 2026-12-05

## Context

`live-integration.yml` and `benchmarks.yml` were `workflow_dispatch`-only. GitHub dispatches a
workflow only if its file exists on the default branch, so neither could run before PR #1 is
merged. The owner asked for live validation *before* merging, without weakening security,
exposing secrets or running untrusted code with elevated permissions.

## Options considered

| Option | Verdict |
|---|---|
| `push` trigger on `feature/**` | Runs on every push (costly, live web on routine pushes); rejected |
| `pull_request_target` | Runs with the base repository's token and secrets while checking out PR code - the classic "pwn request" pattern; rejected |
| `workflow_run` chained from `ci` | Runs in the default-branch context; same problem as dispatch and adds privilege; rejected |
| **`pull_request` + label gate** | Uses the PR's own workflow file, read-only `GITHUB_TOKEN`, no secrets; chosen |

## Decision

Both workflows also trigger on `pull_request` (`labeled`, `synchronize`, `reopened`). Every job
runs only when:

1. the PR carries the label `run-live` (live-integration) or `run-benchmarks` (benchmarks), and
2. the PR's head repository is this repository (`head.repo.full_name == github.repository`),
   so fork PRs never trigger live network runs.

Security properties:

- `permissions: contents: read`; checkout with `persist-credentials: false`.
- No repository secrets are referenced. SearXNG secrets and the compose bearer token are
  generated per run with `openssl rand`, masked, and discarded with the runner.
- SearXNG is bound to `127.0.0.1` on the runner (or to the private compose network).
- Applying a label needs triage/write access, so only maintainers can start a live run;
  removing the label stops further runs on new pushes.
- Workloads are bounded (fixed objectives, quick/standard profiles, job timeouts 20-25 min),
  and job-level concurrency cancels superseded runs per PR (job-level so that a run whose jobs are
  skipped for lack of a label cannot cancel a labelled run).

`workflow_dispatch` is kept for use after merge.

## Consequences

- Live and benchmark evidence can be produced for a feature branch before the owner decides
  to merge.
- A maintainer must add the label deliberately; routine PR checks remain fixture-only.
- If GitHub ever runs `pull_request` workflows with secrets for same-repo PRs, this design
  remains safe because no secret is referenced.
