# Evaluations

`core/` contains reusable evaluation mechanics. Concrete evaluation protocols
live under `catalog/`, so the core remains easy to find as the catalog grows.

An `Evaluation.Config` is one complete, reproducible research experiment. It
composes named campaigns and/or benchmarks and contains every setting needed to
execute that experiment. A/B comparison is represented by multiple complete
evaluation configs, just as PriML represents alternatives as separate
experiments (`exp000`, `exp001`).

`EvaluationRunner` sequences those complete configs and repetitions. Reporting
then compares their receipts; the evaluation definition does not contain a
hidden arm-expansion mechanism.

Concrete evaluations remain under `experimental/gabriel/evals/` until promoted. Shared
composition and execution contracts live in [`core/`](core/); campaign
mechanics remain in [`../campaigns/core/`](../campaigns/core/) and benchmark
mechanics remain in [`../benchmarks/core/`](../benchmarks/core/).
