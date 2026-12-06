"""Bounded retention of canonical evidence packets served in compact form (ADR-0015).

When a transport sends the ``dre-compact/1`` projection to the model, the canonical packet
(content hashes, relevance scores, metrics, every limitation) can be kept here for the
operator or an audit process. It is never served over a network transport and is never
offered to the model, so retrieving it costs no tool call.

Bounds and isolation:

* disabled unless a directory is configured;
* one sub-directory per access scope, named by a SHA-256 digest of the scope, so a scope
  string can never form a path, and one client's packets are never listed with another's;
* at most ``max_packets_per_scope`` files per scope and none older than ``max_age_s``:
  the written scope is pruned on every write, and **every** scope is swept at start-up and at
  most once a minute during writes (REG-022: packets of a scope with no new writes, or left by a
  previous process, outlived ``max_age_s``); each file holds one packet that the engine already
  bounded by its token allowance;
* directories ``0o700`` and files ``0o600`` (on POSIX), written atomically.
"""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
import time
from pathlib import Path

from dre.contracts.models import EvidencePacket

_REQUEST_ID = re.compile(r"^[0-9a-f]{8,64}$")
_SCOPE_DIR = re.compile(r"^[0-9a-f]{32}$")
SWEEP_INTERVAL_S = 60.0
_TMP_MAX_AGE_S = 3600.0  # temporary files of an interrupted write


class CanonicalArchive:
    def __init__(self, root: str | Path, *, max_packets_per_scope: int, max_age_s: float) -> None:
        self.root = Path(root)
        self.max_packets = max_packets_per_scope
        self.max_age_s = max_age_s
        # monotonic clocks may start near 0 (Linux: time since boot), so "never" is -inf, not 0
        self._last_sweep = float("-inf")
        self.sweep()  # expire what an earlier process left behind

    def _scope_dir(self, scope: str) -> Path:
        return self.root / hashlib.sha256(scope.encode("utf-8")).hexdigest()[:32]

    def path_for(self, scope: str, request_id: str) -> Path:
        if not _REQUEST_ID.match(request_id):
            raise ValueError("invalid request id")
        return self._scope_dir(scope) / f"{request_id}.json"

    def store(self, scope: str, packet: EvidencePacket) -> Path:
        d = self._scope_dir(scope)
        d.mkdir(mode=0o700, parents=True, exist_ok=True)
        target = self.path_for(scope, packet.request_id)
        fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(packet.to_compact_json())
            os.chmod(tmp, 0o600)
            os.replace(tmp, target)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        self.prune(scope)
        if time.monotonic() - self._last_sweep >= SWEEP_INTERVAL_S:
            self.sweep()
        return target

    def load(self, scope: str, request_id: str) -> EvidencePacket | None:
        """Canonical packet of ``request_id`` within ``scope`` only (never across scopes)."""
        p = self.path_for(scope, request_id)
        if not p.is_file() or time.time() - p.stat().st_mtime > self.max_age_s:
            return None
        return EvidencePacket.model_validate_json(p.read_text(encoding="utf-8"))

    def prune(self, scope: str) -> int:
        return self._prune_dir(self._scope_dir(scope))

    def sweep(self) -> int:
        """Apply the count and age bounds to every scope; remove stale temporary files."""
        self._last_sweep = time.monotonic()
        if not self.root.is_dir():
            return 0
        removed = 0
        now = time.time()
        for d in self.root.iterdir():
            if not (d.is_dir() and _SCOPE_DIR.match(d.name)):
                continue  # only directories this archive creates
            removed += self._prune_dir(d)
            for t in d.glob(".tmp-*"):
                try:
                    if now - t.stat().st_mtime > _TMP_MAX_AGE_S:
                        t.unlink(missing_ok=True)
                except FileNotFoundError:
                    pass
        return removed

    def _prune_dir(self, d: Path) -> int:
        if not d.is_dir():
            return 0
        now = time.time()
        files = sorted(
            (p for p in d.glob("*.json") if not p.name.startswith(".")),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        removed = 0
        for i, p in enumerate(files):
            if i >= self.max_packets or now - p.stat().st_mtime > self.max_age_s:
                p.unlink(missing_ok=True)
                removed += 1
        return removed
