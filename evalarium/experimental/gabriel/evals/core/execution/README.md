# Evaluation execution

This directory contains the evaluation object, the batch runner, the prepared
run handoff, the CLI launcher, native-runtime checks, Trackinizer phases,
execution results, and the benchmark execution adapter.

Campaign and benchmark implementations remain owned by their respective cores.

## Files

| File | Responsibility |
| --- | --- |
| [`evaluation.py`](evaluation.py) | `Evaluation`: compose campaigns and benchmarks, run one experiment, write the receipt |
| [`prepared_run.py`](prepared_run.py) | `PreparedRun` built once per run for executors and integrations |
| [`runner.py`](runner.py) | `EvaluationRunner`: sequence complete configs and repetitions |
| [`launch.py`](launch.py) | CLI launcher for evaluation factories |
| [`benchmark.py`](benchmark.py) | `BenchmarkRunExecutor` |
| [`trackinizer_phases.py`](trackinizer_phases.py) | Requested Trackinizer phases around a Sagent run |
| [`native_runtime.py`](native_runtime.py) | Pinned native checkout checks |
| [`results.py`](results.py) | `ExecutionResult` and receipt conversion |

## How a run flows

```text
Evaluation.Config
  → launch.py resolves the factory and local runtime
  → Evaluation.run()
  → PreparedRun
  → requested Trackinizer phases
  → campaign executor and/or BenchmarkRunExecutor
  → collector
  → RunReceipt
```

```bash
python -m evalarium.experimental.gabriel.evals.core.execution
```
