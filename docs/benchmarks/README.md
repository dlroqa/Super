# Benchmarks

`benchmarks/run_benchmarks.py` runs the fixture suite (`benchmarks/datasets/fixture_v1.jsonl`, 10
cases) against Baseline B (deterministic DRE) on the recorded fixture corpus. It is triggered manually
via the `benchmarks` workflow; reports are uploaded as the `benchmark-report` artifact and summarized in
the README only after a run exists.

Measured: backend latency cold/warm (fixture backend, no network), serialized-result token estimate,
evidence recall vs expected substrings, citation correctness, numeric integrity, duplicate-query
elimination, injection exclusion.

NOT MEASURED: live web latency, Baseline A (host-controlled agentic loop), Baseline C (auxiliary
models), host inference rounds/tokens/cost, CPU and peak memory. Any inference-saving figure would be an
estimate until a real host integration is measured.
