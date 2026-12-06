"""Process-isolated extraction with platform resource limits (ADR-0021, V04 §16–§21).

- ``protocol``: length-prefixed JSON frames. Never pickle; worker output is validated.
- ``limits``: what each platform can enforce, and how the worker applies it.
- ``worker``: the child process entry point (``python -I -m dre.isolation.worker``).
- ``pool``: the supervisor: a bounded pool of reusable workers with per-document CPU allowance,
  wall-clock kill, recycling, bounded restarts, cancellation and shutdown.

A worker process is **not a security sandbox**. It contains crashes, runaway CPU and memory
where the platform enforces limits, and has no file-write, fork or socket path. It is not
exploit containment: no seccomp, namespaces or privilege separation.
"""
