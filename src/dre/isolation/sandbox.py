"""Linux system-call sandbox for extraction workers (ADR-0025, V05 §17).

The worker installs this filter **last**, after its warm-up and resource limits, so nothing it
legitimately needs later is denied. Two kernel mechanisms, no privileges, no dependency:

- ``PR_SET_NO_NEW_PRIVS``: execve can never gain privileges (setuid, file capabilities).
- A seccomp-BPF filter (``PR_SET_SECCOMP``, ``SECCOMP_MODE_FILTER``). It is a deny-list: every
  system call is allowed except the groups below, which fail with ``EPERM``.

Denied groups (the worker only reads frames from stdin, parses in memory and writes to stdout):

- network: ``socket``, ``socketpair``, ``connect``, ``bind``, ``listen``, ``accept``, ``accept4``;
- processes: ``execve``, ``execveat``, ``fork``, ``vfork``; ``clone`` unless it creates a thread
  (``CLONE_THREAD``); ``clone3`` gets ``ENOSYS`` so the C library falls back to ``clone``.
  (Non-root workers cannot start threads anyway: ``RLIMIT_NPROC`` 0 counts threads too.);
- signals to other processes: ``kill`` and ``tgkill`` unless aimed at the worker itself;
  ``tkill``, ``pidfd_open`` and ``pidfd_send_signal``;
- opening files: ``open``, ``openat``, ``openat2``, ``creat``, ``open_by_handle_at``,
  ``name_to_handle_at``, ``memfd_create``;
- changing the filesystem by path: ``unlink(at)``, ``rename(at/at2)``, ``mkdir(at)``, ``rmdir``,
  ``(sym)link(at)``, ``chmod``/``fchmodat(2)``, ``chown``/``lchown``/``fchownat``, ``truncate``,
  ``mknod(at)``. These need no descriptor, so ``RLIMIT_NOFILE`` and ``RLIMIT_FSIZE`` did not
  stop them;
- kernel attack surface: ``ptrace``, ``process_vm_readv``/``writev``, ``mount``/``umount2`` and
  the new mount API, ``unshare``, ``setns``, ``pivot_root``, ``chroot``, ``kexec_*``, ``bpf``,
  ``perf_event_open``, ``userfaultfd``, ``keyctl``/``add_key``/``request_key``, module
  loading, ``io_uring_*``.

Any other architecture than the one the filter was built for is killed (``SECCOMP_RET_KILL``),
and on x86_64 the x32 ABI (``nr >= 0x40000000``) is denied. Supported: Linux x86_64 and aarch64.
Elsewhere :func:`install` returns False and strict isolation refuses to start (fail closed).

Not covered: reading files through descriptors the worker already holds (stdin, stdout,
stderr only), ``stat``/``access`` on paths (existence of files can be probed, contents cannot
be read), CPU and memory (``RLIMIT_*`` in ``limits.py``). This is an OS-enforced boundary for a
compromised parser in this process; it is not a VM, a container or a namespace.
"""

from __future__ import annotations

import ctypes
import errno
import os
import platform
import struct
import sys
from collections.abc import Sequence

# BPF opcodes
_LD_W_ABS = 0x20
_JEQ_K = 0x15
_JGE_K = 0x35
_JSET_K = 0x45
_RET_K = 0x06

_RET_ALLOW = 0x7FFF0000
_RET_ERRNO = 0x00050000
_RET_KILL_PROCESS = 0x80000000

_PR_SET_NO_NEW_PRIVS = 38
_PR_GET_NO_NEW_PRIVS = 39
_PR_SET_SECCOMP = 22
_PR_GET_SECCOMP = 21
_SECCOMP_MODE_FILTER = 2
_CLONE_THREAD = 0x00010000

# seccomp_data: int nr; u32 arch; u64 ip; u64 args[6]  (little-endian: low word first)
_OFF_NR = 0
_OFF_ARCH = 4
_OFF_ARG0_LO = 16

_X86_64: dict[str, int] = {
    "socket": 41, "connect": 42, "accept": 43, "bind": 49, "listen": 50, "socketpair": 53,
    "accept4": 288, "execve": 59, "execveat": 322, "fork": 57, "vfork": 58, "clone": 56,
    "clone3": 435, "kill": 62, "tkill": 200, "tgkill": 234, "pidfd_open": 434,
    "pidfd_send_signal": 424, "open": 2, "openat": 257, "openat2": 437, "creat": 85,
    "open_by_handle_at": 304, "name_to_handle_at": 303, "memfd_create": 319, "unlink": 87,
    "unlinkat": 263, "rename": 82, "renameat": 264, "renameat2": 316, "mkdir": 83, "mkdirat": 258,
    "rmdir": 84, "link": 86, "linkat": 265, "symlink": 88, "symlinkat": 266, "chmod": 90,
    "fchmodat": 268, "fchmodat2": 452, "chown": 92, "lchown": 94, "fchownat": 260, "truncate": 76,
    "mknod": 133, "mknodat": 259, "ptrace": 101, "process_vm_readv": 310, "process_vm_writev": 311,
    "mount": 165, "umount2": 166, "open_tree": 428, "move_mount": 429, "fsopen": 430,
    "fsmount": 432, "fspick": 433, "mount_setattr": 442, "unshare": 272, "setns": 308,
    "pivot_root": 155, "chroot": 161, "kexec_load": 246, "kexec_file_load": 320, "bpf": 321,
    "perf_event_open": 298, "userfaultfd": 323, "keyctl": 250, "add_key": 248, "request_key": 249,
    "init_module": 175, "finit_module": 313, "delete_module": 176, "io_uring_setup": 425,
    "io_uring_enter": 426, "io_uring_register": 427,
}  # fmt: skip

# asm-generic numbering (no legacy open/fork/unlink/... on aarch64)
_AARCH64: dict[str, int] = {
    "socket": 198, "socketpair": 199, "bind": 200, "listen": 201, "accept": 202, "connect": 203,
    "accept4": 242, "execve": 221, "execveat": 281, "clone": 220, "clone3": 435, "kill": 129,
    "tkill": 130, "tgkill": 131, "pidfd_open": 434, "pidfd_send_signal": 424, "openat": 56,
    "openat2": 437, "open_by_handle_at": 265, "name_to_handle_at": 264, "memfd_create": 279,
    "unlinkat": 35, "renameat": 38, "renameat2": 276, "mkdirat": 34, "linkat": 37, "symlinkat": 36,
    "fchmodat": 53, "fchmodat2": 452, "fchownat": 54, "truncate": 45, "mknodat": 33, "ptrace": 117,
    "process_vm_readv": 270, "process_vm_writev": 271, "mount": 40, "umount2": 39, "open_tree": 428,
    "move_mount": 429, "fsopen": 430, "fsmount": 432, "fspick": 433, "mount_setattr": 442,
    "unshare": 97, "setns": 268, "pivot_root": 41, "chroot": 51, "kexec_load": 104,
    "kexec_file_load": 294, "bpf": 280, "perf_event_open": 241, "userfaultfd": 282, "keyctl": 219,
    "add_key": 217, "request_key": 218, "init_module": 105, "finit_module": 273, "delete_module": 106,
    "io_uring_setup": 425, "io_uring_enter": 426, "io_uring_register": 427,
}  # fmt: skip

_ARCHES: dict[str, tuple[int, dict[str, int]]] = {
    "x86_64": (0xC000003E, _X86_64),
    "amd64": (0xC000003E, _X86_64),
    "aarch64": (0xC00000B7, _AARCH64),
    "arm64": (0xC00000B7, _AARCH64),
}

# conditionally allowed: decided by an argument, not denied outright
_CONDITIONAL = ("clone", "kill", "tgkill", "clone3")


class _SockFprog(ctypes.Structure):
    # defined at import time: creating a Structure subclass lazily imports ctypes._layout
    # (Python 3.14), which needs a descriptor the worker no longer has when install() runs
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]


def supported(machine: str | None = None, plat: str | None = None) -> bool:
    return (plat or sys.platform).startswith("linux") and (machine or platform.machine()).lower() in _ARCHES


def build_filter(machine: str, pid: int) -> list[tuple[int, int, int, int]]:
    """The BPF program as ``(code, jt, jf, k)`` tuples (exposed for tests)."""
    arch, table = _ARCHES[machine.lower()]
    deny = sorted(n for name, n in table.items() if name not in _CONDITIONAL)
    eperm = _RET_ERRNO | errno.EPERM
    prog: list[tuple[int, object, object, int]] = [
        (_LD_W_ABS, 0, 0, _OFF_ARCH),
        (_JEQ_K, 1, 0, arch),
        (_RET_K, 0, 0, _RET_KILL_PROCESS),
        (_LD_W_ABS, 0, 0, _OFF_NR),
    ]
    if table is _X86_64:
        prog.append((_JGE_K, "EPERM", 0, 0x40000000))  # x32 ABI
    prog += [(_JEQ_K, "EPERM", 0, n) for n in deny]
    prog += [
        (_JEQ_K, "CLONE", 0, table["clone"]),
        (_JEQ_K, "SELF", 0, table["kill"]),
        (_JEQ_K, "SELF", 0, table["tgkill"]),
        (_JEQ_K, "ENOSYS", 0, table["clone3"]),
        (_RET_K, 0, 0, _RET_ALLOW),
    ]
    labels: dict[str, int] = {}
    labels["CLONE"] = len(prog)
    prog += [(_LD_W_ABS, 0, 0, _OFF_ARG0_LO), (_JSET_K, "ALLOW", "EPERM", _CLONE_THREAD)]
    labels["SELF"] = len(prog)
    prog += [(_LD_W_ABS, 0, 0, _OFF_ARG0_LO), (_JEQ_K, "ALLOW", "EPERM", pid & 0xFFFFFFFF)]
    labels["ENOSYS"] = len(prog)
    prog.append((_RET_K, 0, 0, _RET_ERRNO | errno.ENOSYS))
    labels["ALLOW"] = len(prog)
    prog.append((_RET_K, 0, 0, _RET_ALLOW))
    labels["EPERM"] = len(prog)
    prog.append((_RET_K, 0, 0, eperm))

    out: list[tuple[int, int, int, int]] = []
    for i, (code, jt, jf, k) in enumerate(prog):

        def rel(t: object, i: int = i) -> int:
            if isinstance(t, str):
                off = labels[t] - (i + 1)
                if not 0 <= off <= 255:
                    raise ValueError("BPF jump out of range")
                return off
            return int(t)  # type: ignore[call-overload,no-any-return]

        out.append((code, rel(jt), rel(jf), k))
    return out


def _pack(prog: Sequence[tuple[int, int, int, int]]) -> bytes:
    return b"".join(struct.pack("=HBBI", c, jt, jf, k) for c, jt, jf, k in prog)


def install() -> dict[str, bool]:
    """Set no_new_privs and install the filter. Returns what took effect (never raises)."""
    applied = {"no_new_privs": False, "seccomp": False}
    if not supported():
        return applied
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        if libc.prctl(_PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
            return applied
        applied["no_new_privs"] = libc.prctl(_PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) == 1
        prog = build_filter(platform.machine(), os.getpid())
        buf = ctypes.create_string_buffer(_pack(prog))
        fprog = _SockFprog(len(prog), ctypes.cast(buf, ctypes.c_void_p).value)
        if libc.prctl(_PR_SET_SECCOMP, _SECCOMP_MODE_FILTER, ctypes.addressof(fprog), 0, 0) != 0:
            return applied
        applied["seccomp"] = libc.prctl(_PR_GET_SECCOMP, 0, 0, 0, 0) == _SECCOMP_MODE_FILTER
    except (OSError, AttributeError, ValueError):
        pass
    return applied
