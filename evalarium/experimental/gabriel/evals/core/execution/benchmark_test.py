"""Tests for executing named benchmark definitions inside an evaluation."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import json

from configgle import Fig

import pytest

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
    Category,
    Panel,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    BenchmarkExecutionResult,
    CaseEvaluationResult,
)
from evalarium.experimental.gabriel.benchmarks.core.manifest.models import (
    BenchmarkCase,
    PanelDefinition,
)
from evalarium.experimental.gabriel.evals.core.definition.evaluation import Evaluation
from evalarium.experimental.gabriel.evals.core.definition.treatments import (
    TreatmentSpec,
)
from evalarium.experimental.gabriel.evals.core.execution.benchmark import (
    BenchmarkRunExecutor,
)
from evalarium.experimental.gabriel.shared.runtime import RuntimeBinding


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from treekle import PlainTree


class FakePanelExecutor:
    """Return the candidate and runtime so the handoff is observable."""

    class Config(Fig["FakePanelExecutor"]):
        pass

    def __init__(self, config: Config) -> None:
        del config

    def execute(
        self,
        *,
        panel: PanelDefinition,
        case: BenchmarkCase,
        candidate: Mapping[str, object],
        runtime: Mapping[str, object],
    ) -> BenchmarkExecutionResult:
        del panel, case
        if candidate.get("fail"):
            raise RuntimeError("panel failed")
        return BenchmarkExecutionResult(
            status="complete",
            output={**candidate, **runtime},
        )


class FakePanelEvaluator:
    """Give each case a fixed score and expose candidate fields as metrics."""

    class Config(Fig["FakePanelEvaluator"]):
        pass

    def __init__(self, config: Config) -> None:
        del config

    def evaluate(
        self,
        *,
        panel: PanelDefinition,
        case: BenchmarkCase,
        execution: BenchmarkExecutionResult,
    ) -> CaseEvaluationResult:
        return CaseEvaluationResult(
            benchmark="example",
            panel=panel.identity,
            case_id=case.case_id,
            split=case.split,
            status="complete",
            metrics={
                "score": 0.75,
                **{
                    f"saw_{key}": 1.0
                    for key in (
                        "candidate_manifest",
                        "change",
                        "extra",
                        "knob",
                        "mode",
                        "treatment_factors",
                    )
                    if key in execution.output
                },
            },
        )


class FakeCaseProvider:
    """Materialize one case without inventing another benchmark definition."""

    class Config(Fig["FakeCaseProvider"]):
        pass

    def __init__(self, config: Config) -> None:
        del config

    def cases(
        self,
        *,
        panel: PanelDefinition,
        runtime: Mapping[str, object],
    ) -> Iterable[BenchmarkCase]:
        del runtime
        return (BenchmarkCase(case_id="provided", panel=panel.identity),)


def _write(path: Path, data: PlainTree) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _benchmark(tmp_path: Path, name: str = "example") -> Benchmark.Config:
    """Create a real Configgle topic backed by category and panel manifests."""
    panel_path = _write(
        tmp_path / f"{name}-panel.json",
        {
            "schema": "rekursiv.benchmark_panel.v1",
            "name": "panel",
            "objective": "measure",
            "cases": [{"case_id": f"{name}-1"}],
        },
    )
    other_path = _write(
        tmp_path / f"{name}-other.json",
        {
            "schema": "rekursiv.benchmark_panel.v1",
            "name": "other",
            "objective": "measure",
            "cases": [{"case_id": f"{name}-2"}],
        },
    )
    category_path = _write(
        tmp_path / f"{name}-category.json",
        {
            "schema": "rekursiv.benchmark_category.v1",
            "name": name,
            "objective": "measure",
            "panels": [panel_path.name, other_path.name],
        },
    )

    panel = Panel.Config()
    panel.name = "panel"
    panel.objective = "measure"
    panel.manifest = panel_path
    panel.executor = FakePanelExecutor.Config()
    panel.evaluator = FakePanelEvaluator.Config()
    panel.case_provider = FakeCaseProvider.Config()
    other = Panel.Config()
    other.name = "other"
    other.objective = "measure"
    other.manifest = other_path
    other.executor = FakePanelExecutor.Config()
    other.evaluator = FakePanelEvaluator.Config()

    category = Category.Config()
    category.name = name
    category.objective = "measure"
    category.manifest = category_path
    category.panels.extend([panel, other])

    benchmark = Benchmark.Config()
    benchmark.name = name
    benchmark.repo = "test"
    benchmark.objective = "measure"
    benchmark.categories.append(category)
    return benchmark


def _executor(**fields: object) -> BenchmarkRunExecutor.Config:
    config = BenchmarkRunExecutor.Config()
    for name, value in fields.items():
        setattr(config, name, value)
    return config


def _evaluation(
    tmp_path: Path,
    executor: BenchmarkRunExecutor.Config,
    *,
    benchmark: Benchmark.Config | None = None,
    benchmarks: dict[str, Benchmark.Config] | None = None,
) -> Evaluation:
    treatment = TreatmentSpec.Config()
    treatment.name = "baseline"
    treatment.description = "baseline"
    treatment.changes["change"] = 1
    runtime = RuntimeBinding.Config()
    runtime.values["mode"] = "test"
    config = Evaluation.Config()
    config.name = "bench-eval"
    config.objective = "measure"
    if benchmark is not None:
        config.benchmarks[benchmark.name] = benchmark
    config.benchmarks.update(benchmarks or {})
    config.executor = executor
    config.output_dir = tmp_path / "runs"
    config.treatments = [treatment]
    config.runtime = runtime
    return config.make()


def _executes(run: Evaluation) -> BenchmarkRunExecutor:
    assert isinstance(run.executor, BenchmarkRunExecutor)
    return run.executor


def test_a_named_benchmark_runs_its_panels(tmp_path: Path) -> None:
    run = _evaluation(
        tmp_path,
        _executor(candidate={"extra": 1}, runtime={"knob": 2}),
        benchmark=_benchmark(tmp_path),
    )

    result = _executes(run).execute(run, run_id="r1")

    assert (result.status, result.run_id) == ("complete", "r1")
    assert result.metrics["example:example/panel.score"] == 0.75
    assert result.metrics["benchmark_complete"] == 1.0
    assert result.metrics["benchmark_count"] == 1.0
    report = Path(str(result.artifacts["benchmark_report"]))
    assert report.is_file()
    assert result.artifacts["benchmark_reports"] == {"example": str(report)}
    assert result.diagnostics == {
        "benchmarks": ["example"],
        "expected_cases": 2,
        "observed_cases": 2,
    }
    for key in ("change", "extra", "knob", "mode", "treatment_factors"):
        assert result.metrics[f"example:example/panel.saw_{key}"] == 1.0


def test_candidate_context_reaches_panels(tmp_path: Path) -> None:
    run = _evaluation(tmp_path, _executor(), benchmark=_benchmark(tmp_path))
    plan = run.prepare_plan(run_id="planned")

    result = _executes(run).execute_with_candidate(
        run,
        run_id="r1",
        plan=plan,
        candidate={"candidate_manifest": {}},
    )

    assert result.status == "complete"
    assert result.metrics["example:example/panel.saw_candidate_manifest"] == 1.0


def test_all_named_benchmarks_run(tmp_path: Path) -> None:
    run = _evaluation(
        tmp_path,
        _executor(),
        benchmarks={name: _benchmark(tmp_path, name) for name in ("first", "second")},
    )

    result = _executes(run).execute(run, run_id="r1")

    assert result.status == "complete"
    assert set(result.artifacts["benchmark_reports"]) == {"first", "second"}
    assert "benchmark_report" not in result.artifacts


def test_one_named_benchmark_can_be_selected(tmp_path: Path) -> None:
    run = _evaluation(
        tmp_path,
        _executor(benchmark_name="second"),
        benchmarks={name: _benchmark(tmp_path, name) for name in ("first", "second")},
    )

    result = _executes(run).execute(run, run_id="r1")

    assert result.diagnostics["benchmarks"] == ["second"]


def test_selected_panels_are_executed(tmp_path: Path) -> None:
    run = _evaluation(
        tmp_path,
        _executor(panels=("other",)),
        benchmark=_benchmark(tmp_path),
    )

    result = _executes(run).execute(run, run_id="r1")

    assert result.status == "complete"
    assert [
        key.removeprefix("example:").removesuffix(".score")
        for key in result.metrics
        if key.endswith(".score")
    ] == ["example/other"]


def test_unknown_benchmark_selection_fails_the_run(tmp_path: Path) -> None:
    run = _evaluation(
        tmp_path,
        _executor(benchmark_name="absent"),
        benchmark=_benchmark(tmp_path),
    )

    result = _executes(run).execute(run, run_id="r1")

    assert result.status == "failed"
    assert "unknown evaluation benchmark" in (result.failure_reason or "")


def test_empty_benchmark_definition_fails_the_run(tmp_path: Path) -> None:
    benchmark = Benchmark.Config()
    benchmark.name = "empty"
    benchmark.repo = "test"
    benchmark.objective = "measure"
    run = _evaluation(tmp_path, _executor(), benchmark=benchmark)

    result = _executes(run).execute(run, run_id="r1")

    assert result.status == "failed"
    assert "at least one category" in (result.failure_reason or "")


def test_an_evaluation_without_benchmarks_fails_the_run(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="at least one campaign or benchmark"):
        _evaluation(tmp_path, _executor())
