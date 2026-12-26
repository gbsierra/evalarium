# Evaluation core

`evals.core` is the neutral layer that wires **campaigns** and **benchmarks**
together into reproducible evaluation experiments. It does not own swarm
execution, benchmark scoring, prompts, datasets, or a universal notion of a
winning metric. One `Evaluation.Config` is one complete experiment; comparison
is done by passing multiple complete configs to `EvaluationRunner`.

## Modules

| Module | What it owns |
| --- | --- |
| [`execution/evaluation.py`](execution/evaluation.py) | `Evaluation` and its complete Configgle definition |
| [`execution/launch.py`](execution/launch.py) | CLI launcher for evaluation factories |
| [`execution/runner.py`](execution/runner.py) | `EvaluationRunner` (sequences complete configs and repetitions) |
| [`definition/integrations.py`](definition/integrations.py) | Optional native integration bindings used by a complete evaluation |
| [`execution/plan.py`](execution/plan.py) | `ExecutionPlan` and the helpers that build it for one run |
| [`execution/benchmark.py`](execution/benchmark.py) | `BenchmarkRunExecutor` (runs a benchmark via `benchmarks.core.run_benchmark()`) |
| [`execution/results.py`](execution/results.py) | `ExecutionResult` and receipt conversion |
| [`execution/lifecycle.py`](execution/lifecycle.py) | Generic target lifecycle phases |
| [`execution/native_runtime.py`](execution/native_runtime.py) | Pinned native checkout checks |
| [`evidence/`](evidence/) | `RunReceipt`, `CandidateManifest`, `EvaluationExecution`, and `EvaluationRun` |
| [`reporting/comparison.py`](reporting/comparison.py) | Optional explicit scalar comparison of receipts |

## How the pieces fit

- **Declared pieces:** `Evaluation.run()` executes the campaigns and
  benchmarks named on the evaluation config, then records one receipt.
- **Campaign backend:** a campaign evaluation injects the campaign executor.
- **Benchmark measurement:** a declared benchmark is run through
  `BenchmarkRunExecutor` and `benchmarks.core.run_benchmark()`. Suite and
  panel selection live on that benchmark config.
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
runner receives finalized, independent definitions. Native wiring is passed
through `integrations`. There is no `Treatment`, selected arm, or treatment
list in the evaluation core.
