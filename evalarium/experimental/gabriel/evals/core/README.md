# Evaluation core

`evals.core` is the neutral layer that wires **campaigns** and **benchmarks**
together into reproducible evaluation experiments. It does not own swarm
execution, benchmark scoring, prompts, datasets, or a universal notion of a
winning metric. One `Evaluation.Config` is one complete experiment; comparison
is done by passing multiple complete configs to `EvaluationRunner`.

The evaluation factory docstring is the human research contract. Launch copies
it onto `Evaluation.Config.doc`. The campaign prompt names the native task and
tells Sagent how to use it. The evaluation owns the research problem.

## Modules

| Module | What it owns |
| --- | --- |
| [`execution/evaluation.py`](execution/evaluation.py) | `Evaluation` and its complete Configgle definition |
| [`execution/launch.py`](execution/launch.py) | CLI launcher for evaluation factories |
| [`execution/runner.py`](execution/runner.py) | `EvaluationRunner` (sequences complete configs and repetitions) |
| [`definition/integrations.py`](definition/integrations.py) | Optional native integration bindings used by a complete evaluation |
| [`execution/prepared_run.py`](execution/prepared_run.py) | `PreparedRun` and the helpers that build it for one run |
| [`execution/benchmark.py`](execution/benchmark.py) | `BenchmarkRunExecutor` (runs a benchmark via `benchmarks.core.run_benchmark()`) |
| [`execution/results.py`](execution/results.py) | `ExecutionResult` and receipt conversion |
| [`execution/trackinizer_phases.py`](execution/trackinizer_phases.py) | Trackinizer phases requested around a Sagent run |
| [`execution/native_runtime.py`](execution/native_runtime.py) | Pinned native checkout checks |
| [`evidence/`](evidence/) | `RunReceipt`, `CandidateManifest`, `EvaluationExecution`, and `EvaluationRun` |
| [`reporting/comparison.py`](reporting/comparison.py) | Optional explicit scalar comparison of receipts |

## How the pieces fit

- **Declared pieces:** `Evaluation.run()` executes the campaigns and
  benchmarks named on the evaluation config, then records one receipt.
- **Campaign backend:** a campaign evaluation injects the campaign executor.
- **Benchmark measurement:** a declared benchmark is run through
  `BenchmarkRunExecutor`. `benchmarks.core.execution.prepare` loads the
  recipe and selects suite or panels; `run_benchmark()` then measures them.
- **Trackinizer phases:** a Sagent evaluation may request Trackinizer
  phases. `Evaluation` builds the Trackinizer adapter and runs those phases.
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
