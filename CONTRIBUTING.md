# Contributing

1. Read `docs/specifications/` (MASTER_SPECIFICATION, DAY_ONE_DIRECTIVE, README_GOVERNANCE).
2. Work on a feature branch; keep commits coherent.
3. Reference requirement IDs; update `docs/specifications/traceability.yaml` and regenerate with
   `uv run python scripts/gen_traceability.py`.
4. Update README.md in the same change as any user-visible behaviour, interface, configuration,
   performance or security change (README_GOVERNANCE).
5. Add tests (and a regression test for each defect fixed). Routine tests must not use the live network.
6. GitHub Actions is the authoritative validation. Local checks are optional:

```bash
uv sync --group dev
uv run ruff format --check src tests && uv run ruff check src tests && uv run mypy
uv run pytest -m "not live"
```

Use the PR template checklist.
