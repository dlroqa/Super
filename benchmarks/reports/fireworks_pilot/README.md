# Fireworks pilot records

Records of the owner-authorized Fireworks.ai pilot
([FIREWORKS_PILOT.md](../../../docs/benchmarks/FIREWORKS_PILOT.md)). Every file here comes
from a real run in the development Codespace; nothing is simulated.

- `ledger_export.json`: the spending ledger, non-secret. It is written at `init`, and its
  presence prevents re-creating the ledger.
- `run-<stage>-<time>.json`: per-run summary rows and ledger totals.
- `sessions/*.json`: per-session usage, tool calls and assistant messages.

The SQLite ledger itself (`ledger.sqlite3`) is not committed. No credential or request header is
stored in any file.
