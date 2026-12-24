# Evaluation core

`evals.core` is the neutral layer that wires **campaigns** and **benchmarks**
together into reproducible evaluation runs. It does not own swarm execution,
benchmark scoring, prompts, datasets, or a universal notion of a winning metric
— it declares what changes between arms and runs each arm independently.

## Modules

| Module | What it owns |
| --- | --- |
| [`definition/evaluation.py`](definition/evaluation.py) | `Evaluation` and the evaluation protocol's Configgle definitions, including named campaign and benchmark collections |
| [`definition/treatments.py`](definition/treatments.py) | `TreatmentSpec`, `TreatmentFactor`, and `IntegrationBinding` (what varies per arm) |
| [`execution/plan.py`](execution/plan.py) | `ExecutionPlan` (the per-run handoff to executors and integrations) |
| [`execution/benchmark.py`](execution/benchmark.py) | `BenchmarkRunExecutor` (runs a benchmark via `benchmarks.core.run_benchmark()`) |
| [`evidence/`](evidence/) | `CandidateManifest`, `TreatmentRun`, and `EvaluationRun` persisted handoffs and records |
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
- **One arm per run:** Each invocation executes a single selected treatment;
  receipts preserve all emitted metrics for later, evaluation-specific analysis.

## How treatments work

- **`overrides`** are typed Configgle `PATH=VALUE` overlays. Each arm is
  resolved from a fresh base config, with base and resolved snapshot hashes
  recorded on `ExecutionPlan`. (`changes` is only a human-readable summary.)
- **`factors`** hold reusable domain A/B variables — runtime code reads them by
  name, and benchmarks receive them under `candidate["treatment_factors"]`.
- **Explicit arm fields** (`target_name`, `prompt`, `sagent`,
  `integrations`) declare what differs between arms. Everything else stays
  controlled unless an override names it.
