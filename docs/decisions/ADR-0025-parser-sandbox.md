# ADR-0025: Parser sandbox with no_new_privs and a seccomp deny-list; strict mode requires it

- Status: **accepted** (implemented; verification pending CI on this branch)
- Date: 2026-12-07
- Requirements: REQ-EXT-006, REQ-SEC-006, REQ-BUD-004 (strict profile). Related: ADR-0021
  (process isolation), REG-027 (`RLIMIT_NOFILE`).
- Directive: [V05 §14, §17, §18](../specifications/V05_DIRECTIVE.md)

## Context

Extraction workers (ADR-0021) already run with a sanitized environment, an empty working
directory, closed inherited descriptors, `RLIMIT_CPU`, `RLIMIT_AS` (Linux), `RLIMIT_FSIZE` 0,
`RLIMIT_NPROC` 0 and, since REG-027, `RLIMIT_NOFILE` at the lowest free descriptor. That left
three gaps for a parser compromised by a hostile document:

1. **Path-based filesystem changes.** `unlink`, `rename`, `chmod`, `chown`, `mkdir`, `link`,
   `truncate` need no descriptor, so neither `RLIMIT_NOFILE` nor `RLIMIT_FSIZE` stops them. A
   compromised worker could delete or re-permission any file the service user can.
2. **Signals.** `kill` to any process of the same user (including the DRE server).
3. **Root.** `RLIMIT_NPROC` does not bind root, so a worker running as root (common in
   containers) could fork and exec.

## Decision

Install, as the worker's last start-up step, `PR_SET_NO_NEW_PRIVS` and a seccomp-BPF filter
(`src/dre/isolation/sandbox.py`). It is built with `ctypes` and needs no dependency and no
privilege. It is a deny-list that returns `EPERM` for:

- network: `socket`, `socketpair`, `connect`, `bind`, `listen`, `accept`, `accept4`;
- processes: `execve(at)`, `fork`, `vfork`, `clone` without `CLONE_THREAD`; `clone3`
  returns `ENOSYS`;
- signals: `kill` and `tgkill` to anything but the worker itself, plus `tkill` and `pidfd_*`;
- opening files: `open`, `openat`, `openat2`, `creat`, the `*_handle_at` calls and
  `memfd_create`;
- path-based changes: `unlink(at)`, `rename(at/at2)`, `mkdir(at)`, `rmdir`, `(sym)link(at)`,
  `chmod`/`fchmodat(2)`, `chown`/`lchown`/`fchownat`, `truncate` and `mknod(at)`;
- kernel surface: `ptrace`, `process_vm_*`, `mount`/`umount2` and the new mount API, `unshare`,
  `setns`, `pivot_root`, `chroot`, `kexec_*`, `bpf`, `perf_event_open`, `userfaultfd`, the
  key-management calls, module loading and `io_uring_*`.

The filter kills the process on a foreign architecture and denies the x32 ABI on x86_64.
Syscall tables exist for x86_64 and aarch64.

**Strict mode** (`defaults.isolation.mode: strict`) now needs hard CPU, hard memory **and** the
filter (`capabilities().strict_available`). Each strict worker must confirm in its hello frame
every key in `STRICT_REQUIRED` (`cpu`, `memory`, `fsize`, `nofile`, `no_new_privs`, `seccomp`),
or it is discarded and the run fails (fail closed). Portable `process` mode installs the filter
wherever it is supported and runs without it elsewhere.

## Alternatives considered

- **Namespaces** (unprivileged user and network namespaces): Ubuntu 24.04 restricts unprivileged
  user namespaces through AppArmor by default, and many container runtimes forbid them. They
  would not work where DRE is most likely to run without extra privileges, which V05 §17 rules
  out.
- **Landlock:** an unprivileged filesystem allow-list on kernel 5.13+. It overlaps with the
  `open` denial plus `RLIMIT_NOFILE` here, and it would add a kernel-version dependency. It can
  be added later if a worker ever needs file access.
- **libseccomp / bubblewrap / nsjail / gVisor:** these are a dependency or a framework for
  roughly 60 lines of BPF. V05 §17 says not to adopt a framework merely because it exists.
- **Allow-list filter:** a tighter boundary, but CPython and its C extensions call a large and
  version-dependent set of syscalls. A missed one kills a legitimate parse. The deny-list
  targets the effects that matter for the threat model.

## Consequences

- Locally (Linux x86_64, Python 3.14) the full non-live suite passes. Every probe in
  `tests/security/test_parser_sandbox.py` is denied, the victim file is unchanged, and
  extraction still works.
- **Defect found while implementing:** on Python 3.14, defining a `ctypes.Structure` subclass
  lazily imports `ctypes._layout`. Inside `install()`, after `RLIMIT_NOFILE`, that import
  failed, and the filter was silently not installed. Strict mode refused to start the worker,
  which is the designed fail-closed path. The struct is now defined at import time, and the
  strict test asserts `seccomp: true`.
- The denial error changes from `EMFILE` to `EPERM` for opens and sockets on Linux.
- macOS and Windows gain nothing, and strict mode stays refused there.
- Not covered:
  - `stat`/`access` on paths: existence can be probed, contents cannot be read.
  - Reading from descriptors the worker already holds (stdin, stdout, stderr only).
  - Side channels.
  - Kernel bugs in allowed syscalls.
- The filter is not a substitute for not exposing DRE publicly.
