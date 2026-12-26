"""Configgle-built bridge from a reusable benchmark to an evaluation run."""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from dataclasses import field
from typing import TYPE_CHECKING

from configgle import Fig
from treekle import PlainTree

from evalarium.experimental.gabriel.benchmarks.core.execution.prepare import (
    load_benchmark_from_config,
    panels_for_benchmark_run,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.runner import (
    BenchmarkRun,
    run_benchmark,
)
from evalarium.experimental.gabriel.evals.core.execution.results import (
    ExecutionResult,
)


if TYPE_CHECKING:
    from pathlib import Path

    from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
        Benchmark,
    )
    from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
        BenchmarkCaseProvider,
        BenchmarkEvaluator,
        BenchmarkExecutor,
    )
    from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
        ResolvedBenchmark,
    )
    from evalarium.experimental.gabriel.evals.core.execution.evaluation import (
        Evaluation,
    )
    from evalarium.experimental.gabriel.evals.core.execution.prepared_run import (
        PreparedRun,
    )


class BenchmarkRunExecutor:
    """Execute a declared benchmark as an evaluation executor.

    The benchmark definition is factual data loaded by Treekle-backed loaders;
    panel adapters remain Configgle-injected building blocks owned by the
    benchmark package. The adapter translates the resulting benchmark report
    into the shared evaluation ``ExecutionResult`` without duplicating panel
    execution or scoring logic.
    """

    class Config(Fig["BenchmarkRunExecutor"]):
        dry_run: bool = False
        """Build no benchmark workload when true; useful for config-only pilots."""

        runtime: MutableMapping[str, PlainTree] = field(
            default_factory=dict[str, PlainTree],
        )
        """Opaque operator/runtime context passed to benchmark panel executors."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.dry_run = config.dry_run
        self.runtime = dict(config.runtime)

    def execute(
        self,
        eval_run: Evaluation,
        *,
        run_id: str,
        prepared_run: PreparedRun | None = None,
        candidate: Mapping[str, PlainTree] | None = None,
    ) -> ExecutionResult:
        """Run the selected benchmark panels and normalize their reports.

        Args:
          eval_run: The evaluation; its named benchmarks are executed.
          run_id: The run.
          prepared_run: The prepared run; prepared here when not given.
          candidate: Candidate context from a campaign stage.

        Returns:
          result: Each panel metric's mean as ``benchmark:panel.metric``,
            whether every report is complete, and the report paths; a
            ``dry_run`` result when disabled; or why it failed.

        """
        if self.dry_run:
            return ExecutionResult(
                status="dry_run",
                diagnostics={
                    "note": (
                        "benchmark execution disabled; "  # pragma: no mutate[diagnostic-text] -- Wording is for people.
                        "set executor.dry_run=false to execute panels."  # pragma: no mutate[diagnostic-text] -- Wording is for people.
                    ),
                },
                run_id=run_id,
            )
        if prepared_run is None:
            prepared_run = eval_run.prepare_run(run_id=run_id)
        try:
            runs = [
                self._run(benchmark, prepared_run, candidate or {})
                for benchmark in self._benchmarks(eval_run)
            ]
        except Exception as error:  # noqa: BLE001 -- Any adapter failure becomes a failed result.
            return ExecutionResult(
                status="failed",
                failure_reason=f"{type(error).__name__}: {error}",
                run_id=run_id,
            )
        complete = bool(runs) and all(run.report.complete for run, _ in runs)
        metrics: dict[str, PlainTree] = {
            f"{run.definition.name}:{panel.panel}.{name}": float(values["mean"])
            for run, _ in runs
            for panel in run.report.panels
            for name, values in panel.metrics.items()
        }
        metrics["benchmark_complete"] = float(complete)
        metrics["benchmark_count"] = float(len(runs))
        report_paths: dict[str, PlainTree] = {
            run.definition.name: str(path) for run, path in runs
        }
        artifacts: dict[str, PlainTree] = {"benchmark_reports": report_paths}
        if len(report_paths) == 1:
            artifacts["benchmark_report"] = next(iter(report_paths.values()))
        return ExecutionResult(
            status="complete" if complete else "incomplete",
            artifacts=artifacts,
            metrics=metrics,
            diagnostics={
                "benchmarks": [run.definition.name for run, _ in runs],
                "expected_cases": sum(run.report.expected_cases for run, _ in runs),
                "observed_cases": sum(run.report.observed_cases for run, _ in runs),
            },
            run_id=run_id,
        )

    def _run(
        self,
        component: Benchmark,
        prepared_run: PreparedRun,
        candidate: Mapping[str, PlainTree],
    ) -> tuple[BenchmarkRun, Path]:
        """Run one benchmark and write its report."""
        definition, executors, evaluators, case_providers = _topic(component)
        run = run_benchmark(
            definition,
            executors=executors,
            evaluators=evaluators,
            candidate=dict(candidate),
            runtime=dict(self.runtime),
            panels=panels_for_benchmark_run(component, definition),
            case_providers=case_providers,
        )
        return run, run.report.write(
            prepared_run.output_dir / f"benchmark_{definition.name}.json",
        )

    def _benchmarks(self, eval_run: Evaluation) -> tuple[Benchmark, ...]:
        """Return the named benchmarks this executor should run."""
        if not eval_run.benchmarks:
            raise ValueError(
                "BenchmarkRunExecutor requires an evaluation benchmark",  # pragma: no mutate[diagnostic-text] -- Wording is for people.
            )
        return tuple(eval_run.benchmarks.values())


def _topic(
    topic: Benchmark,
) -> tuple[
    ResolvedBenchmark,
    dict[str, BenchmarkExecutor],
    dict[str, BenchmarkEvaluator],
    dict[str, BenchmarkCaseProvider],
]:
    """Load a benchmark with the panel adapters it injects."""
    executors: dict[str, BenchmarkExecutor] = {}
    evaluators: dict[str, BenchmarkEvaluator] = {}
    case_providers: dict[str, BenchmarkCaseProvider] = {}
    for identity, panel in topic.panels.items():
        if panel.executor is not None:
            executors[identity] = panel.executor
        if panel.evaluator is not None:
            evaluators[identity] = panel.evaluator
        if panel.case_provider is not None:
            case_providers[identity] = panel.case_provider
    return load_benchmark_from_config(topic), executors, evaluators, case_providers


__all__ = ["BenchmarkRunExecutor"]
