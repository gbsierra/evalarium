# Evaluation core

`evals.core` is the neutral layer that wires **campaigns** and **benchmarks**
together into reproducible evaluation experiments. It does not own swarm
execution, benchmark scoring, prompts, datasets, or a universal notion of a
winning metric. One `Evaluation.Config` is one complete experiment; comparison
is done by passing multiple complete configs to `EvaluationRunner`.

## Modules

| Module | What it owns |
| --- | --- |
| [`definition/evaluation.py`](definition/evaluation.py) | `Evaluation` and its complete Configgle definition |
| [`definition/integrations.py`](definition/integrations.py) | Optional native integration bindings used by a complete evaluation |
| [`execution/plan.py`](execution/plan.py) | `ExecutionPlan` (the per-run handoff to executors and integrations) |
| [`execution/benchmark.py`](execution/benchmark.py) | `BenchmarkRunExecutor` (runs a benchmark via `benchmarks.core.run_benchmark()`) |
| [`evidence/`](evidence/) | `CandidateManifest`, `EvaluationExecution`, and `EvaluationRun` persisted handoffs and records |
| [`reporting/comparison.py`](reporting/comparison.py) | Optional explicit scalar comparison of receipts |

## How the pieces fit

- **Benchmark-only run:** `BenchmarkRunExecutor` loads the factual benchmark
  definition, runs `benchmarks.core.run_benchmark()`, and records the normal
  receipt plus a benchmark report artifact.
- **Campaign + benchmark run:** `CampaignBenchmarkPipelineExecutor` runs each
  named campaign stage first, passes normalized outputs through
  `CandidateManifest` (no raw executor objects or native internals), then runs
  each named benchmark stage and emits grouped `campaigns` and `benchmarks`
  result fields.
- **One experiment per run:** Each invocation executes one complete evaluation;
  receipts preserve all emitted metrics for later comparison.

## How A/B comparison works

Create complete configs independently:

```python
baseline = baseline_evaluation()
systemone = systemone_evaluation()
result = EvaluationRunner.run((baseline, systemone))
```

Each config may use Configgle overrides while it is being constructed, but the
runner receives finalized, independent definitions. Candidate-specific values
are passed through `candidate`; native wiring is passed through
`integrations`. There is no `Treatment`, selected arm, or treatment list in the
evaluation core.
