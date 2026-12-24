# Evaluations

`core/` contains reusable evaluation mechanics. Concrete evaluation protocols
live under `catalog/`, so the core remains easy to find as the catalog grows.

Evaluations are the composition boundary for reproducible research comparisons.
An evaluation declares named campaigns and named benchmarks, then declares the
treatments, controls, metrics, and evidence policy used to compare them.

Concrete evaluations remain under `experimental/gabriel/evals/` until promoted. Shared
composition and execution contracts live in [`core/`](core/); campaign
mechanics remain in [`../campaigns/core/`](../campaigns/core/) and benchmark
mechanics remain in [`../benchmarks/core/`](../benchmarks/core/).
