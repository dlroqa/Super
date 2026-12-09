"""Extraction worker process: ``python -I -m dre.isolation.worker --memory-mb N --cpu-hard-s N``.

Applies its resource limits **before** reading any input, then serves frames from stdin
(document in) to stdout (extracted text out) until EOF. Nothing else is written to stdout.

Handlers are a closed set keyed by ``kind``. The test-only kinds (prefixed ``_``) exist only
when the parent passes ``--test-hooks``; no setting or transport can enable that flag.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections.abc import Callable
from typing import Any

from dre.isolation import sandbox
from dre.isolation.limits import (
    allow_document_cpu,
    apply_worker_limits,
    cpu_used_s,
    deny_new_descriptors,
    deny_new_processes,
    die_with_parent,
    prefer_oom_kill,
)
from dre.isolation.protocol import (
    MAX_REQUEST_BYTES,
    MAX_RESPONSE_BYTES,
    FrameError,
    encode,
    read_frame_sync,
)

Handler = Callable[[dict[str, Any]], dict[str, Any]]


def _disable_sockets() -> None:
    """Defence in depth: the worker never needs the network (not a containment boundary)."""
    import socket

    def _refuse(*_a: object, **_k: object) -> Any:
        raise OSError("network access is disabled in the extraction worker")

    socket.socket = _refuse  # type: ignore[assignment, misc]
    socket.create_connection = _refuse  # type: ignore[assignment]
    socket.getaddrinfo = _refuse  # type: ignore[assignment]


_WARM_HTML = (
    "<html><head><title>Warm-up</title><meta name='date' content='2025-01-01'></head><body>"
    "<article><h1>Warm-up</h1>"
    + "<p>This paragraph loads the extractor's lazy parts once.</p>"
    * 8
    + "</article>"
    "</body></html>"
)


def _warm_up() -> None:
    """Load what extraction would otherwise load lazily, while files can still be opened.

    After ``deny_new_descriptors`` no module or data file can be read, so every codec is
    imported (``zipfile`` and the parsers look codecs up by name at run time), trafilatura's
    settings are read, and one small page is extracted to pull in its lazy imports. A sweep over
    every HTML, PDF and Office fixture found ``_strptime`` as the only other late import.
    """
    import contextlib
    import encodings
    import importlib
    import pkgutil

    for m in pkgutil.iter_modules(encodings.__path__):
        with contextlib.suppress(ImportError):  # platform-only codecs (mbcs, oem on Windows)
            importlib.import_module(f"encodings.{m.name}")
    # datetime.strptime imports _strptime on first use (PDF dates)
    importlib.import_module("_strptime")
    from dre.evidence.extraction import load_trafilatura_settings

    load_trafilatura_settings()
    _html({"html": _WARM_HTML, "url": "https://warm-up.invalid/", "max_tree_size": 50_000})


def _html(req: dict[str, Any]) -> dict[str, Any]:
    from dre.evidence.extraction import _extract_sync_meta

    text, title, date, canonical = _extract_sync_meta(
        str(req["html"]), str(req["url"]), int(req.get("max_tree_size", 50_000))
    )
    return {"text": text, "title": title, "date": date, "canonical": canonical}


PDF_SOFT_CPU_SHARE = 0.75


def _pdf(req: dict[str, Any]) -> dict[str, Any]:
    """Text layer of a PDF (ADR-0022). Pages are joined by a blank line; ``spans`` gives each
    page's ``["page=N", start, end]`` in the joined text, so passages keep their page."""
    import base64

    from dre.evidence.documents import extract_pdf_sync

    data = base64.b64decode(str(req["data"]), validate=True)
    out = extract_pdf_sync(
        data,
        max_pages=int(req["max_pages"]),
        max_chars=int(req["max_chars"]),
        max_stream_bytes=int(req["max_stream_bytes"]),
        # REG-043: stop reading pages at a share of the document's CPU allowance and return them;
        # the hard limit (RLIMIT_CPU, supervisor) still kills at the full allowance
        cpu_budget_s=PDF_SOFT_CPU_SHARE * float(req.get("cpu_s", 1.0)),
    )
    text, spans = _join([(f"page={int(n)}", t) for n, t in out["pages"]])
    return {
        "text": text,
        "title": out["title"],
        "date": out["date"],
        "canonical": None,
        "spans": spans,
        "parts_total": out["page_count"],
        "parts_read": out["pages_read"],
        "truncated": out["truncated"],
        "stopped_cpu": out["stopped_cpu"],
    }


def _join(parts: list[tuple[str, str]]) -> tuple[str, list[list[Any]]]:
    """Join part texts with a blank line; return the text and ``[locator, start, end]`` spans."""
    from dre.security.content import strip_control_chars

    texts: list[str] = []
    spans: list[list[Any]] = []
    pos = 0
    for loc, raw in parts:
        clean = strip_control_chars(raw).strip()
        if not clean:
            continue
        if texts:
            pos += 2  # the "\n\n" separator
        spans.append([loc, pos, pos + len(clean)])
        texts.append(clean)
        pos += len(clean)
    return "\n\n".join(texts), spans


def _office(kind: str) -> Handler:
    def handler(req: dict[str, Any]) -> dict[str, Any]:
        import base64

        from dre.evidence.office import extract_office_sync

        data = base64.b64decode(str(req["data"]), validate=True)
        out = extract_office_sync(kind, data, {k: int(v) for k, v in req.items() if k.startswith("max_")})
        text, spans = _join(out["parts"])
        return {
            "text": text,
            "title": out["title"],
            "date": out["date"],
            "canonical": None,
            "spans": spans,
            "parts_total": out["parts_total"],
            "parts_read": out["parts_read"],
            "truncated": out["truncated"],
        }

    return handler


HANDLERS: dict[str, Handler] = {
    "html": _html,
    "docx": _office("docx"),
    "xlsx": _office("xlsx"),
    "pptx": _office("pptx"),
}


def _test_hooks() -> dict[str, Handler]:
    def burn(req: dict[str, Any]) -> dict[str, Any]:
        end = cpu_used_s() + float(req.get("seconds", 10))
        x = 0
        while cpu_used_s() < end:
            x += 1
        return {"text": str(x), "title": "", "date": None, "canonical": None}

    def alloc(req: dict[str, Any]) -> dict[str, Any]:
        blocks = [bytearray(1024 * 1024) for _ in range(int(req.get("mb", 4096)))]
        for b in blocks:  # touch every page: resident, not just reserved address space
            b[::4096] = b"\x01" * len(b[::4096])
        time.sleep(float(req.get("hold_s", 0)))  # hold it (cancellation under memory pressure)
        return {"text": str(len(blocks)), "title": "", "date": None, "canonical": None}

    def sleep(req: dict[str, Any]) -> dict[str, Any]:
        time.sleep(float(req.get("seconds", 10)))
        return {"text": "slept", "title": "", "date": None, "canonical": None}

    def crash(_req: dict[str, Any]) -> dict[str, Any]:
        os._exit(70)

    def garbage(_req: dict[str, Any]) -> dict[str, Any]:
        sys.stdout.buffer.write(b"\x00\x00\x00\x05nope!")
        sys.stdout.buffer.flush()
        return {"text": "", "title": "", "date": None, "canonical": None}

    def big(req: dict[str, Any]) -> dict[str, Any]:
        return {"text": "x" * int(req.get("chars", 1000)), "title": "", "date": None, "canonical": None}

    def probe(req: dict[str, Any]) -> dict[str, Any]:
        what = str(req.get("what"))
        try:
            if what == "net":
                import socket

                socket.create_connection(("192.0.2.1", 80), timeout=0.1)
            elif what == "fork":
                # test hook: proves that fork is denied
                import subprocess  # nosec B404

                subprocess.run([sys.executable, "-c", "pass"], check=True, timeout=5)  # nosec B603
            elif what == "write":
                with open("probe.txt", "wb") as fh:
                    fh.write(b"x" * 10)
                    fh.flush()
            elif what == "raw_socket":  # bypasses the patched socket module
                import _socket

                _socket.socket().close()
            elif what == "read":
                with open(str(req.get("path", os.devnull)), "rb") as fh:
                    fh.read(1)
            elif what == "unlink":  # path-based: needs no descriptor (ADR-0025)
                os.unlink(str(req["path"]))
            elif what == "rename":
                os.rename(str(req["path"]), str(req["path"]) + ".moved")
            elif what == "chmod":
                os.chmod(str(req["path"]), 0o777)  # nosec B103 - test probe: must be denied  # noqa: S103
            elif what == "mkdir":
                os.mkdir(str(req["path"]))
            elif what == "signal_parent":
                os.kill(os.getppid(), 0)
            elif what == "cgroup_write":  # ADR-0035: leave the group, or raise its memory.max
                with open(str(req["path"]), "w", encoding="ascii") as fh:
                    fh.write(str(req.get("value", "0")))
            elif what == "env":
                return {"text": ",".join(sorted(os.environ)), "title": "", "date": None, "canonical": None}
            outcome = "allowed"
        except (OSError, MemoryError) as exc:
            outcome = f"denied:{type(exc).__name__}"
        return {"text": outcome, "title": "", "date": None, "canonical": None}

    return {
        "_burn": burn,
        "_alloc": alloc,
        "_sleep": sleep,
        "_crash": crash,
        "_garbage": garbage,
        "_big": big,
        "_probe": probe,
    }


def _write(obj: dict[str, Any]) -> None:
    try:
        frame = encode(obj, MAX_RESPONSE_BYTES)
    except FrameError:
        frame = encode({"id": obj.get("id"), "ok": False, "error": "output_too_large"}, MAX_RESPONSE_BYTES)
    sys.stdout.buffer.write(frame)
    sys.stdout.buffer.flush()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--memory-mb", type=int, required=True)
    ap.add_argument("--cpu-hard-s", type=int, required=True)
    ap.add_argument("--test-hooks", action="store_true")
    # ADR-0034: a stage worker also serves the pure post-retrieval stages (closed set)
    ap.add_argument("--stages", action="store_true")
    # ADR-0035: join the engine's delegated worker cgroup before anything else (no parser is
    # imported and no frame is read before this); the descriptor is closed right away, and the
    # strict system-call filter installed below denies opening it again
    ap.add_argument("--cgroup-procs")
    args = ap.parse_args(argv)
    cgroup: str | None = None
    if args.cgroup_procs:
        from dre.isolation.cgroup import join

        cgroup = join(args.cgroup_procs)
        if cgroup is None:
            return 4  # could not join: the supervisor reports a start failure
    die_with_parent()
    oom_first = prefer_oom_kill()  # before RLIMIT_FSIZE 0 and the descriptor cap
    applied = apply_worker_limits(memory_bytes=args.memory_mb * 1024 * 1024, cpu_hard_s=args.cpu_hard_s)
    applied["oom_first"] = oom_first
    if args.cgroup_procs:
        applied["cgroup"] = cgroup is not None
    # warm imports before fork/exec is denied (imports never fork, but some probe for helpers)
    import trafilatura  # noqa: F401

    from dre.evidence import documents, extraction, office  # noqa: F401

    try:  # optional extra (`pdf`): the kind exists only when the parser is installed
        import pypdf  # noqa: F401

        HANDLERS["pdf"] = _pdf
    except ImportError:
        pass

    if args.stages:
        from dre.evidence import stages

        HANDLERS["stage"] = stages.run_stage
        stages.run_stage(  # load lazy parts (regexes, caches) before the descriptor cap
            {
                "stage": "score_passages",
                "passages": [["Warm-up passage about 4.2 released in 2025.", "warm up", 0.0, False]],
                "query_terms": ["warm"],
                "aliases": [],
                "facts": ["warm-up release date"],
                "objective": "Who released warm-up 4.2?",
                "wanted_ids": ["4.2"],
            }
        )
        stages.run_stage({"stage": "simhash", "texts": ["warm up text"]})
        stages.run_stage(  # injection patterns and bounding (final consolidation §7)
            {
                "stage": "prepare_document",
                "texts": ["Warm-up passage."],
                "terms": ["warm"],
                "limit": 10,
                "bound": True,
            }
        )
        stages.run_stage(  # dedup and sizing (final integration §7)
            {
                "stage": "dedup_passages",
                "texts": ["Warm-up 4.2 was not released.", "Warm-up 4.2 was not released."],
                "hashes": ["a", "b"],
                "keys": ["k1", "k2"],
                "dup_doc": [False, False],
            }
        )
        stages.run_stage(
            {
                "stage": "size_evidence",
                "rows": [["Warm-up 4.2 was released in 2025.", "k1", 1.0, False]],
                "conflicts": [],
                "contexts": {"k1": "warm up"},
                "query": "warm-up release",
                "required_facts": ["warm-up release date"],
                "min_sources": 1,
                "relative_floor": 0.5,
                "coverage_floor": 0.2,
            }
        )
    if args.test_hooks:
        HANDLERS.update(_test_hooks())
    _warm_up()
    applied["nproc"] = deny_new_processes()
    _disable_sockets()
    applied["nofile"] = deny_new_descriptors()  # imports above need descriptors
    applied.update(sandbox.install())  # last: seccomp + no_new_privs on Linux (ADR-0025)
    hello: dict[str, Any] = {"ready": True, "pid": os.getpid(), "applied": applied, "kinds": sorted(HANDLERS)}
    if cgroup is not None:
        hello["cgroup"] = cgroup
    _write(hello)
    stdin = sys.stdin.buffer
    while True:
        try:
            req = read_frame_sync(stdin, MAX_REQUEST_BYTES)
        except FrameError:
            return 2
        if req is None:
            return 0
        rid = req.get("id")
        handler = HANDLERS.get(str(req.get("kind")))
        if handler is None:
            _write({"id": rid, "ok": False, "error": "unsupported_kind"})
            continue
        allow_document_cpu(float(req.get("cpu_s", 1.0)))
        t0 = cpu_used_s()
        try:
            out = handler(req)
            resp: dict[str, Any] = {"id": rid, "ok": True, **out}
        except documents.DocumentRejected as exc:  # a property of the document, not a crash
            resp = {"id": rid, "ok": False, "error": exc.kind}
        except MemoryError:
            _write({"id": rid, "ok": False, "error": "memory_limit"})
            return 3  # heap state is suspect after MemoryError: let the supervisor replace us
        except Exception as exc:  # any parser failure becomes an explicit result
            resp = {"id": rid, "ok": False, "error": "parse_error", "detail": type(exc).__name__[:64]}
        resp["cpu_ms"] = round((cpu_used_s() - t0) * 1000, 3)
        _write(resp)


if __name__ == "__main__":
    sys.exit(main())
