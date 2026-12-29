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
| [`definition.py`](definition.py) | `Evaluation` and its complete Configgle definition |
| [`contracts.py`](contracts.py) | `PreparedRun`, `ExecutionResult`, `Executor`, and `Collector` |
| [`local.py`](local.py) | Post-`make()` local runtime path overlay |
| [`prepare.py`](prepare.py) | Builds one `PreparedRun` and binds the Trackinizer adapter |
| [`run.py`](run.py) | Runs one evaluation, Trackinizer lifecycle, and writes the receipt |
| [`batch.py`](batch.py) | `EvaluationRunner` (sequences complete configs and repetitions) |
| [`cli.py`](cli.py) | CLI launcher (`python -m evalarium.experimental.gabriel.evals.core`) |
| [`executors/knowop.py`](executors/knowop.py) | `KnowOpExecutor` (runs a Sagent session via KnowOp) |
| [`executors/benchmark.py`](executors/benchmark.py) | `BenchmarkRunExecutor` (runs a benchmark via `benchmarks.core.run_benchmark()`) |
| [`evidence/`](evidence/) | `RunReceipt`, `CandidateManifest`, `EvaluationExecution`, `EvaluationRun`, and receipt comparison |

## How the pieces fit

- **Declared pieces:** `run_evaluation()` executes the campaigns and
  benchmarks named on the evaluation config, then records one receipt.
- **Campaign backend:** a campaign evaluation uses KnowOp when `executor` is empty.
- **Benchmark measurement:** a declared benchmark is run through
  `BenchmarkRunExecutor`. The evaluation attaches a catalog `Benchmark`.
  `benchmarks.core.execution.prepare` loads that benchmark; the evaluation
  may name the panels and cases to measure; `run_benchmark()` then
  measures that slice.
- **Trackinizer lifecycle:** a Sagent evaluation that names a Trackinizer
  graph runs the standard lifecycle. `prepare_run()` builds the
  Trackinizer adapter and `run_evaluation()` runs preflight, prepare,
  restore when `initial_export` is set, inspect, and collect_artifacts.
- **One experiment per run:** Each invocation executes one complete evaluation;
  receipts preserve all emitted metrics for later comparison.

## How A/B comparison works

Create complete configs independently:

```python
baseline = baseline_evaluation()
systemone = systemone_evaluation()
result = EvaluationRunner.run(
    (baseline, systemone),
    local_runtimes=(baseline_local, systemone_local),
)
```

Each config may use Configgle overrides while it is being constructed, but the
runner receives finalized, independent definitions. Session values come from
`runtime.knowop.session_environment`, declared `session_paths`, and the
evaluation runtime. There is no `Treatment`, selected arm, or treatment
list in the evaluation core.
