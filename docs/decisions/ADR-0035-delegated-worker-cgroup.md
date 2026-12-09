# ADR-0035: Optional delegated worker cgroup

- Status: **implemented as opt-in and experimental** ([final consolidation directive §4–§6](../specifications/V05_RC_FINAL_CONSOLIDATION_DIRECTIVE.md));
  PR #41, merged 2026-12-09 under the final integration directive. Default `off`.
- Date: 2026-12-09
- Kind: resource control (security-relevant), opt-in
- Requirements: REQ-BUD-004 (stays **IN_PROGRESS**), INV-006, INV-015. Related: ADR-0025,
  ADR-0026, ADR-0033 (which evaluated this alternative and did not implement it), ADR-0034.
- Code: [src/dre/isolation/cgroup.py](../../src/dre/isolation/cgroup.py), `WorkerPool(cgroup=)`,
  worker `--cgroup-procs`, `ResearchEngine.worker_cgroup`.
- Checks:
  - [tests/security/test_delegated_worker_cgroup.py](../../tests/security/test_delegated_worker_cgroup.py)
    uses a simulated tree. It covers the logic, not kernel behaviour.
  - [scripts/delegated_cgroup_check.py](../../scripts/delegated_cgroup_check.py) runs on the
    real kernel in the CI job `delegated-cgroup`.

## Context

ADR-0033 contains REG-039 in `strict` by **admission**. The workers' permitted memory
(`RLIMIT_AS`) plus the service side must fit the cgroup ceiling, and every spawn reserves its
share. However, the workers and the service still share one `memory.max`, and `RLIMIT_AS` limits
address space, not resident memory. A delegated child cgroup for the workers is the stronger
form. With it, a memory OOM caused by workers is resolved by the kernel inside the workers'
group, and the service is outside that group.

## Decision

`defaults.isolation.worker_cgroup: delegated`, with `worker_cgroup_path` and
`worker_cgroup_memory_mb`. It is valid only with `mode: strict` and
`service_memory_ceiling: required`. The configuration validator refuses every other
combination. The engine checks again, so settings built without validation cannot drop the
requested containment silently.

**Operator prerequisites.** DRE validates these and never changes host settings:

1. A cgroup v2 directory **D** is delegated to the service's user: the directory and its
   `cgroup.procs`, `cgroup.subtree_control` and `cgroup.threads`. Examples are systemd
   `Delegate=yes` or an explicit `chown` by the operator.
2. The service runs in a leaf **below** D, not in D itself. Moving a worker from the service's
   cgroup into a sibling group needs write access to their common ancestor, D. The kernel's "no
   internal processes" rule also keeps processes out of D once controllers are enabled there.
3. `memory` is enabled in `D/cgroup.subtree_control`.

A default `docker run` mounts `/sys/fs/cgroup` read-only, so containers need operator
configuration. That is a deployment requirement of this opt-in mode only.

**Start-up** (`WorkerCgroup.prepare`) fails closed with the reason unless all of the following
hold:

- the platform is Linux with a cgroup v2 hierarchy;
- D is an absolute path below the root, without symbolic links;
- D, its `cgroup.procs` and its `cgroup.subtree_control` are owned by this service's user and are
  writable (the subtree is delegated to this deployment);
- `memory` is available in D and enabled for its children;
- the service runs in a leaf below D;
- every ancestor `memory.max` is readable, so the effective ancestor ceiling is known;
- the group limit is at least 64 MiB, at most the effective ancestor ceiling, and at most the
  worker share admitted by the strict envelope (`MemoryEnvelope.capacity`). It must fit the
  parent resource envelope. The ADR-0033 envelope and its reservations stay unchanged.

Then it creates `D/dre-workers-<pid>-<random>` with an exclusive `mkdir`, so no instance can adopt
another instance's group. It writes `memory.max` (and `memory.swap.max` 0 where that file exists)
and reads `memory.max` back. Any failure removes the group.

**Placement.** No untrusted input is processed outside the group.

- The worker writes `0` to the group's `cgroup.procs` as its first action, before it imports a
  parser or reads a frame. Only interpreter start-up runs outside the group.
- The supervisor confirms membership from `/proc/<pid>/cgroup` before it uses the worker.
  Otherwise the worker is discarded (`start_failed`).
- A worker that cannot join exits before reading any input, which is also `start_failed`.

**Escape prevention.**

- Delegated mode requires `strict`. Its seccomp filter (ADR-0025), installed at the end of worker
  start-up, denies `open`, `openat`, `chmod`, `mkdir` and the other path operations.
- The join descriptor is closed before the filter is installed.
- A worker can therefore write neither `cgroup.procs` (to leave the group) nor `memory.max` (to
  raise its limit), nor another group's files.
- `process` mode has no such filter, which is why it is refused.

**Runtime and cleanup.**

- Parser and stage pools share the group.
- A worker killed by the group's OOM killer is reported as `memory_limit`: it died by SIGKILL
  while the group's `oom_kill` counter rose. Each kill is claimed once across both pools.
- `engine.aclose` closes the group after the pools: it writes `cgroup.kill` for any straggler,
  waits until the group is empty, then removes it with `rmdir`.
- On kernels without `cgroup.kill`, the fallback signals individual pids. It never signals pid
  ≤ 0 or the service.
- If engine start-up fails after the group exists, the group is removed.

**Concurrent instances.** Each engine has its own group and never touches others. Same-user
service instances are trusted code. Separate users give OS-enforced separation between
instances.

## Verification

### Simulated tree

`tests/security/test_delegated_worker_cgroup.py` runs on Linux and macOS (33 tests). On Windows
it checks the explicit platform refusal.

**What it covers:**

- valid delegation;
- missing, foreign-owned and unwritable delegation;
- unreadable controllers;
- memory not available or not enabled;
- unreadable or garbage ancestor ceilings;
- insufficient ancestor capacity;
- groups too large for the envelope, and groups too small;
- a service in D or outside D;
- path shape;
- invalid configuration;
- separate groups per instance;
- removal after a failed configuration;
- the supervisor refusing an unconfirmed member, and a worker that cannot join;
- OOM attribution;
- the engine re-check for unvalidated settings;
- a kill fallback that never signals a process group.

**Defects found while building it:**

- Tests: a bogus `0` in `cgroup.procs` made the pre-5.14 kill fallback signal the whole process
  group.
- First real-kernel run:
  - unvalidated settings silently ignored `delegated` outside strict;
  - two kills in one OOM episode were reported once.

### Real kernel

**Setup:** CI job `delegated-cgroup`,
[ci 48226266381](https://github.com/dlroqa/Super/actions/runs/48226266381) on `c1fc93e`; kernel
7.0, cgroup v2; report in the job artifact.

- The job acts as the operator on the ephemeral runner (with `sudo`). It creates `dre-ci` with
  `memory.max` 4 GiB, delegates `dre-ci/dre` to the runner user, and starts the check in
  `dre-ci/dre/service`.
- Workers: 2 × `RLIMIT_AS` 1536 MiB; group `memory.max` 512 MiB.

**All 22 checks passed:**

| Check | Result |
|---|---|
| Refusals | missing delegation, root-owned subtree, memory not enabled, a group above the 4 GiB ancestor ceiling, and `process` mode (configuration and engine) are all refused with explicit messages. No group is left behind. |
| Research in the group | a fixture request is COMPLETE. Parser and stage workers are confirmed in the group, and the service is outside it. |
| Escape | from a worker, writing D's `cgroup.procs`, the service leaf's `cgroup.procs` or the group's `memory.max` gives `PermissionError` (seccomp). The worker is still in the group and `memory.max` is unchanged. |
| One worker above the group (640 MiB, below `RLIMIT_AS`) | `memory_limit`; group `oom_kill` +1 |
| Concurrent workers (3 rounds × 2 × 358 MiB) | 6/6 `memory_limit` |
| Original REG-039 workload (3 rounds × 2 workers allocating 4× the ceiling) | 6/6 `memory_limit`. The zero-filled pages are resident, so the 512 MiB group binds before `RLIMIT_AS`. |
| Cancellation while two workers hold memory | live workers 0, group empty, reservations 0 |
| Replacement | the pool serves afterwards; reservations are released after close |
| Start-up failure (unwritable `cgroup.procs`) | `start_failed`; reservation released, nothing left in the group |
| Shutdown | `engine.aclose` removes the group. A group closed with a worker inside kills it and is removed. |
| Group counters at the end | `max` 655, `oom` 24, `oom_kill` 13; `memory.peak` 512 MiB, the configured ceiling |
| **Service cgroup** | `oom` 0, `oom_kill` 0. Service RSS 63 MiB, alive throughout. |
| Remaining processes | none |

**Overhead** (single runs, same job):

| | strict | strict + delegated |
|---|---|---|
| Engine start | 1.5 ms | 2.0 ms |
| Fixture request (cold, warm, warm) | 1396, 19, 17 ms | 1404, 18, 18 ms |
| Parser and stage worker start | 685 / 688 ms | 689 / 695 ms |

### Not established

- **Repetition:** each real-kernel case ran once per job. Only 3 rounds were repeated within a
  case; there were not several independent runs.
- **Other kernels and deployments:** only one GitHub-hosted kernel (7.0) and an operator setup
  done with `sudo`. A systemd `Delegate=yes` unit and a container with a writable cgroup mount
  are documented but **not verified**.
- **Owner infrastructure:** delegation was not enabled on the owner's infrastructure, including
  the development Codespace.

## What this is not

- Protection against the service's own memory growth: that remains the ADR-0033 envelope and
  its per-spawn check.
- A CPU limit: CPU stays with the supervisor and `RLIMIT_CPU`.
- Available on macOS or Windows, or without operator delegation.
- A closure of REQ-BUD-004: see the final consolidation report. Aggregate service memory and
  whole-request CPU remain open.
