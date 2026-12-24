# Benchmark Configgle definitions

This directory contains only the Configgle definitions used to bind and
vary benchmarks:

- `Benchmark.Config` — one factual manifest plus panel adapter bindings;
- `Panel.Config` — the injected executor, evaluator, and case provider.

These objects are not loaded benchmark facts. Facts and manifest loaders live
in `../manifest/`.
