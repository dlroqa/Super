"""Persistent, transaction-safe spending ledger for the Fireworks pilot (directive §6–§9).

Money is integer nano-USD (1 USD = 1,000,000,000 nUSD); no floating point is used for any
spending decision. Every reservation is one SQLite ``BEGIN IMMEDIATE`` transaction that refuses
when ``settled + outstanding + new > operational ceiling``. Outstanding means every request that
was reserved but not settled from trustworthy usage: ``RESERVED`` (not yet sent), ``SENT``
(on the wire) and ``AMBIGUOUS`` (sent, outcome or usage unknown). Nothing outstanding is ever
released automatically, except a ``RESERVED`` row whose request provably never left the process.

A ``halt`` blocks every new reservation until cleared with a recorded reason (missing or
contradictory usage, an ambiguous failure, a bound that did not hold).

``BenchmarkLock`` (an exclusive ``flock``) allows one benchmark process per ledger, so two
processes cannot spend the same allowance. The ledger stores no credentials and no prompts.
"""

from __future__ import annotations

import contextlib
import json
import os
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

NANO_PER_USD = 1_000_000_000
AUTHORIZATION_ID = "FW-2026-12-08-USD1"  # FIREWORKS_BENCHMARK_DIRECTIVE.md, owner authorization
TOTAL_CEILING_NUSD = 1 * NANO_PER_USD  # $1.00 absolute
OPERATIONAL_CEILING_NUSD = 800_000_000  # $0.80; the $0.20 remainder is a safety reserve
OUTSTANDING = ("RESERVED", "SENT", "AMBIGUOUS")


class LedgerError(Exception):
    """The ledger refuses: budget, halt, unknown pricing, or an inconsistent state."""


class BudgetRefused(LedgerError):
    pass


class Halted(LedgerError):
    pass


@dataclass(frozen=True)
class Rates:
    """Integer nano-USD per token, derived exactly from USD per million tokens."""

    model: str
    input_nusd: int
    cached_nusd: int
    output_nusd: int

    @staticmethod
    def from_pricing(pricing: dict[str, Any], model: str) -> Rates:
        models = pricing.get("models") or {}
        if model not in models:
            raise LedgerError(f"unknown model rates for {model!r}; refusing")
        m = models[model]

        def per_token(key: str) -> int:
            raw = m.get(key)
            if not isinstance(raw, str):
                raise LedgerError(f"pricing {key} must be a decimal string, got {raw!r}")
            v = Decimal(raw) * NANO_PER_USD / 1_000_000
            if v <= 0 or v != v.to_integral_value():
                raise LedgerError(f"pricing {key}={raw} is not positive and exact in nano-USD per token")
            return int(v)

        rates = Rates(
            model,
            per_token("input_usd_per_million"),
            per_token("cached_input_usd_per_million"),
            per_token("output_usd_per_million"),
        )
        if rates.cached_nusd > rates.input_nusd:
            raise LedgerError("pricing: cached input above uncached input")
        return rates

    def reservation(self, input_tokens_bound: int, max_completion_tokens: int) -> int:
        """Conservative maximum charge: every input token at the uncached rate (no cache assumed)."""
        if input_tokens_bound < 0 or max_completion_tokens <= 0:
            raise LedgerError("invalid bounds")
        return input_tokens_bound * self.input_nusd + max_completion_tokens * self.output_nusd

    def calculated(self, prompt: int, cached: int, output: int) -> int:
        """Cost at published rates (COMPUTED; not a bill)."""
        return (prompt - cached) * self.input_nusd + cached * self.cached_nusd + output * self.output_nusd

    def conservative(self, prompt: int, output: int) -> int:
        """Ledger charge: cached tokens charged at the uncached rate (an upper bound)."""
        return prompt * self.input_nusd + output * self.output_nusd


def usd(nusd: int) -> str:
    return f"{Decimal(nusd) / NANO_PER_USD:.9f}"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Ledger:
    def __init__(self, path: Path, *, operational_ceiling: int = OPERATIONAL_CEILING_NUSD) -> None:
        if operational_ceiling > OPERATIONAL_CEILING_NUSD:
            raise LedgerError("operational ceiling above the authorized $0.80")
        self.path = Path(path)
        self.ceiling = operational_ceiling
        if not self.path.exists():
            raise LedgerError(f"ledger {self.path} does not exist; create it with init_ledger()")
        self._db = sqlite3.connect(self.path, isolation_level=None, timeout=30)
        self._db.row_factory = sqlite3.Row
        meta = self.meta()
        if meta.get("authorization_id") != AUTHORIZATION_ID:
            raise LedgerError("ledger belongs to a different authorization")

    # --- setup ----------------------------------------------------------------------------

    @staticmethod
    def init_ledger(path: Path, *, model: str, pricing_ref: dict[str, Any]) -> Ledger:
        path = Path(path)
        if path.exists():
            raise LedgerError(f"{path} exists; a ledger is never re-created (budget cannot be reset)")
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path, isolation_level=None)
        db.executescript(
            """
            CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE requests (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              created TEXT NOT NULL, updated TEXT NOT NULL,
              session TEXT, objective TEXT, condition TEXT, round INTEGER,
              model TEXT NOT NULL, status TEXT NOT NULL,
              reserved_nusd INTEGER NOT NULL, charged_nusd INTEGER, calculated_nusd INTEGER,
              input_bound INTEGER, max_completion INTEGER,
              prompt_tokens INTEGER, cached_tokens INTEGER, completion_tokens INTEGER,
              reasoning_tokens INTEGER, provider_request_id TEXT, response_model TEXT, note TEXT);
            CREATE TABLE halts (
              id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT NOT NULL, reason TEXT NOT NULL,
              cleared TEXT, cleared_reason TEXT);
            """
        )
        rows = {
            "authorization_id": AUTHORIZATION_ID,
            "provider": "fireworks.ai (standard serverless)",
            "model": model,
            "total_ceiling_nusd": str(TOTAL_CEILING_NUSD),
            "operational_ceiling_nusd": str(OPERATIONAL_CEILING_NUSD),
            "pricing_ref": json.dumps(pricing_ref, sort_keys=True),
            "created": _now(),
        }
        db.executemany("INSERT INTO meta VALUES (?, ?)", list(rows.items()))
        db.close()
        return Ledger(path)

    def meta(self) -> dict[str, str]:
        return {r["key"]: r["value"] for r in self._db.execute("SELECT key, value FROM meta")}

    @contextlib.contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        self._db.execute("BEGIN IMMEDIATE")
        try:
            yield self._db
        except BaseException:
            self._db.execute("ROLLBACK")
            raise
        self._db.execute("COMMIT")

    # --- accounting -----------------------------------------------------------------------

    @staticmethod
    def _totals(db: sqlite3.Connection) -> tuple[int, int]:
        settled = db.execute(
            "SELECT COALESCE(SUM(charged_nusd),0) FROM requests WHERE status='SETTLED'"
        ).fetchone()[0]
        q = f"SELECT COALESCE(SUM(reserved_nusd),0) FROM requests WHERE status IN {OUTSTANDING!r}"
        return int(settled), int(db.execute(q).fetchone()[0])

    def totals(self) -> dict[str, Any]:
        settled, outstanding = self._totals(self._db)
        return {
            "settled_nusd": settled,
            "outstanding_nusd": outstanding,
            "remaining_operational_nusd": self.ceiling - settled - outstanding,
            "settled_usd": usd(settled),
            "outstanding_usd": usd(outstanding),
            "remaining_operational_usd": usd(self.ceiling - settled - outstanding),
            "halted": self.active_halt(),
        }

    def active_halt(self) -> str | None:
        r = self._db.execute("SELECT reason FROM halts WHERE cleared IS NULL ORDER BY id LIMIT 1").fetchone()
        return r["reason"] if r else None

    def remaining(self) -> int:
        settled, outstanding = self._totals(self._db)
        return self.ceiling - settled - outstanding

    def reserve(
        self,
        *,
        amount: int,
        model: str,
        input_bound: int,
        max_completion: int,
        session: str = "",
        objective: str = "",
        condition: str = "",
        round_no: int = 0,
    ) -> int:
        if amount <= 0:
            raise LedgerError("reservation must be positive")
        with self._tx() as db:
            halt = db.execute("SELECT reason FROM halts WHERE cleared IS NULL LIMIT 1").fetchone()
            if halt:
                raise Halted(f"paid execution halted: {halt['reason']}")
            settled, outstanding = self._totals(db)
            if settled + outstanding + amount > self.ceiling:
                raise BudgetRefused(
                    f"settled {usd(settled)} + outstanding {usd(outstanding)} + new {usd(amount)} "
                    f"> operational ceiling {usd(self.ceiling)}"
                )
            cur = db.execute(
                "INSERT INTO requests (created, updated, session, objective, condition, round, model, "
                "status, reserved_nusd, input_bound, max_completion) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    _now(),
                    _now(),
                    session,
                    objective,
                    condition,
                    round_no,
                    model,
                    "RESERVED",
                    amount,
                    input_bound,
                    max_completion,
                ),
            )
            return int(cur.lastrowid or 0)

    def _status(self, rid: int) -> str:
        r = self._db.execute("SELECT status FROM requests WHERE id=?", (rid,)).fetchone()
        if r is None:
            raise LedgerError(f"no request {rid}")
        return str(r["status"])

    def mark_sent(self, rid: int) -> None:
        with self._tx() as db:
            if self._status(rid) != "RESERVED":
                raise LedgerError(f"request {rid} is not RESERVED")
            db.execute("UPDATE requests SET status='SENT', updated=? WHERE id=?", (_now(), rid))

    def release_unsent(self, rid: int, note: str) -> None:
        """Only for a request that never left the process."""
        with self._tx() as db:
            if self._status(rid) != "RESERVED":
                raise LedgerError(f"request {rid} was sent or settled; it cannot be released")
            db.execute(
                "UPDATE requests SET status='UNSENT_RELEASED', charged_nusd=0, updated=?, note=? WHERE id=?",
                (_now(), note, rid),
            )

    def settle(
        self,
        rid: int,
        *,
        rates: Rates,
        prompt: int,
        cached: int,
        completion: int,
        reasoning: int | None,
        provider_request_id: str | None,
        response_model: str | None,
    ) -> dict[str, int]:
        """Settle from provider usage. Contradictory usage keeps the reservation and halts."""
        row = self._db.execute("SELECT * FROM requests WHERE id=?", (rid,)).fetchone()
        if row is None or row["status"] != "SENT":
            raise LedgerError(f"request {rid} is not SENT")
        problems = []
        if min(prompt, cached, completion) < 0 or cached > prompt:
            problems.append("negative or inconsistent token counts")
        if completion > row["max_completion"]:
            problems.append(f"completion_tokens {completion} > max_tokens {row['max_completion']}")
        if prompt > row["input_bound"]:
            problems.append(f"prompt_tokens {prompt} > reserved input bound {row['input_bound']}")
        # reasoning tokens are assumed to be inside completion_tokens (OpenAI convention); a
        # report that contradicts that is charged on top and treated as a broken bound
        billable_out = completion
        if reasoning is not None and reasoning > completion:
            billable_out = completion + reasoning
            problems.append(f"reasoning_tokens {reasoning} > completion_tokens {completion}")
        if response_model is not None and response_model != row["model"]:
            problems.append(f"response model {response_model!r} != requested {row['model']!r}")
        charged = rates.conservative(prompt, billable_out)
        calc = rates.calculated(prompt, cached, billable_out)
        if charged > row["reserved_nusd"]:
            problems.append(f"charge {usd(charged)} > reservation {usd(row['reserved_nusd'])}")
        with self._tx() as db:
            status = "SETTLED"
            if problems:
                # keep the larger of reservation and charge outstanding; stop paid execution
                status = "AMBIGUOUS"
                db.execute(
                    "UPDATE requests SET reserved_nusd=MAX(reserved_nusd, ?) WHERE id=?", (charged, rid)
                )
                db.execute(
                    "INSERT INTO halts (created, reason) VALUES (?, ?)",
                    (_now(), f"request {rid}: " + "; ".join(problems)),
                )
            db.execute(
                "UPDATE requests SET status=?, updated=?, charged_nusd=?, calculated_nusd=?, "
                "prompt_tokens=?, cached_tokens=?, completion_tokens=?, reasoning_tokens=?, "
                "provider_request_id=?, response_model=?, note=? WHERE id=?",
                (
                    status,
                    _now(),
                    charged,
                    calc,
                    prompt,
                    cached,
                    completion,
                    reasoning,
                    provider_request_id,
                    response_model,
                    "; ".join(problems) or None,
                    rid,
                ),
            )
        if problems:
            raise Halted("; ".join(problems))
        return {"charged_nusd": charged, "calculated_nusd": calc}

    def mark_ambiguous(self, rid: int, reason: str) -> None:
        """Sent, outcome unknown (timeout, error, missing usage): keep the reservation, halt."""
        with self._tx() as db:
            db.execute(
                "UPDATE requests SET status='AMBIGUOUS', updated=?, note=? WHERE id=?", (_now(), reason, rid)
            )
            db.execute(
                "INSERT INTO halts (created, reason) VALUES (?, ?)", (_now(), f"request {rid}: {reason}")
            )

    def recover_stale(self) -> list[int]:
        """At start: a RESERVED row never left a crashed process (released); SENT becomes AMBIGUOUS."""
        stale = []
        for r in self._db.execute("SELECT id, status FROM requests WHERE status IN ('RESERVED','SENT')"):
            stale.append((int(r["id"]), r["status"]))
        for rid, st in stale:
            if st == "RESERVED":
                self.release_unsent(rid, "stale reservation from an interrupted run; never sent")
            else:
                self.mark_ambiguous(rid, "interrupted while the request was on the wire")
        return [rid for rid, _ in stale]

    def reconcile(self, rid: int, *, charged_nusd: int, evidence: str) -> None:
        """Owner-evidenced settlement of an AMBIGUOUS request (e.g. provider usage dashboard)."""
        if not evidence.strip():
            raise LedgerError("reconciliation needs evidence")
        with self._tx() as db:
            if self._status(rid) != "AMBIGUOUS":
                raise LedgerError(f"request {rid} is not AMBIGUOUS")
            db.execute(
                "UPDATE requests SET status='SETTLED', charged_nusd=?, updated=?, note=COALESCE(note,'')||? "
                "WHERE id=?",
                (charged_nusd, _now(), f" | reconciled: {evidence}", rid),
            )

    def write_off(self, rid: int, evidence: str) -> None:
        """Close an AMBIGUOUS request at its full reservation (the conservative closure)."""
        r = self._db.execute("SELECT reserved_nusd FROM requests WHERE id=?", (rid,)).fetchone()
        self.reconcile(
            rid, charged_nusd=int(r["reserved_nusd"]), evidence=f"written off at reservation; {evidence}"
        )

    def conservative_debit(self, key: str, amount_nusd: int, evidence: str) -> bool:
        """Record an owner-authorized conservative debit against the cumulative allowance.

        Not a request and not DRE's usage: a SETTLED row with ``condition='DEBIT'`` that counts
        toward ``settled`` (so it reduces the remaining allowance). Idempotent per ``key``;
        returns False if that debit was already recorded. Debits are never reversed: the ledger
        has no method that reclaims allowance (mandatory closure §14)."""
        if amount_nusd <= 0 or not evidence.strip() or not key.strip():
            raise LedgerError("a debit needs a positive amount, a key and evidence")
        with self._tx() as db:
            if db.execute(
                "SELECT COUNT(*) FROM requests WHERE condition='DEBIT' AND session=?", (key,)
            ).fetchone()[0]:
                return False
            settled, outstanding = self._totals(db)
            if settled + outstanding + amount_nusd > TOTAL_CEILING_NUSD:
                raise BudgetRefused("debit would exceed the absolute $1.00 ceiling")
            now = _now()
            db.execute(
                "INSERT INTO requests (created, updated, session, condition, model, status, reserved_nusd, "
                "charged_nusd, note) VALUES (?, ?, ?, 'DEBIT', 'unattributed', 'SETTLED', ?, ?, ?)",
                (now, now, key, amount_nusd, amount_nusd, evidence),
            )
        return True

    def clear_halt(self, reason: str) -> None:
        if not reason.strip():
            raise LedgerError("clearing a halt needs a reason")
        with self._tx() as db:
            if db.execute(
                f"SELECT COUNT(*) FROM requests WHERE status IN {('SENT', 'AMBIGUOUS')!r}"
            ).fetchone()[0]:
                raise LedgerError("unreconciled requests remain; reconcile or write them off first")
            db.execute("UPDATE halts SET cleared=?, cleared_reason=? WHERE cleared IS NULL", (_now(), reason))

    def rows(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._db.execute("SELECT * FROM requests ORDER BY id")]

    def export(self) -> dict[str, Any]:
        """Non-secret JSON export (committed with the report)."""
        meta = self.meta()
        meta["pricing_ref"] = json.loads(meta["pricing_ref"])
        return {
            "meta": meta,
            "totals": self.totals(),
            "requests": self.rows(),
            "halts": [dict(r) for r in self._db.execute("SELECT * FROM halts ORDER BY id")],
        }

    def close(self) -> None:
        self._db.close()


class BenchmarkLock:
    """Exclusive, non-blocking per-ledger process lock."""

    def __init__(self, ledger_path: Path) -> None:
        self.path = Path(str(ledger_path) + ".lock")
        self._fd: int | None = None

    def __enter__(self) -> BenchmarkLock:
        import fcntl  # POSIX only: paid runs happen in the Linux Codespace

        fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            os.close(fd)
            raise LedgerError("another benchmark process holds this ledger") from exc
        self._fd = fd
        return self

    def __exit__(self, *exc: object) -> None:
        if self._fd is not None:
            import fcntl

            fcntl.flock(self._fd, fcntl.LOCK_UN)
            os.close(self._fd)
            self._fd = None
