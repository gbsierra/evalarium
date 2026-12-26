from __future__ import annotations

from typing import TYPE_CHECKING

import json

from configgle import Fig, Makeable

import pytest

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
    Panel,
)
from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.evals.core.execution.benchmark import (
    BenchmarkRunExecutor,
)
from evalarium.experimental.gabriel.evals.core.execution.benchmark_test import (
    FakeCaseProvider,
    FakePanelEvaluator,
    FakePanelExecutor,
)
from evalarium.experimental.gabriel.evals.core.execution.evaluation import Evaluation
from evalarium.experimental.gabriel.evals.core.execution.results import (
    ExecutionResult,
)
from evalarium.experimental.gabriel.evals.core.execution.runner import EvaluationRunner
from evalarium.experimental.gabriel.lib.files import sha256
from evalarium.experimental.gabriel.shared.prompts import Prompt


if TYPE_CHECKING:
    from pathlib import Path


class NoOpExecutor:
    """Test executor that returns a configured result without native work."""

    class Config(Fig["NoOpExecutor"]):
        status: str = "complete"
        """Status written to the emitted ExecutionResult."""

        note: str = "No native work submitted."
        """Diagnostic message recorded on the result."""

    def __init__(self, config: Config) -> None:
        self.status = config.status
        self.note = config.note

    def execute(
        self,
        eval_run: Evaluation,
        *,
        run_id: str,
        plan: object | None = None,
    ) -> ExecutionResult:
        """Return a configured result without invoking native tools."""
        del plan
        return ExecutionResult(
            status=self.status,
            diagnostics={"note": self.note, "evaluation": eval_run.name},
            run_id=run_id,
        )


def _config(name: str) -> Evaluation.Config:
    config = Evaluation.Config()
    config.name = name
    config.campaigns["campaign"] = Campaign.Config(
        name="campaign",
    )
    config.executor = NoOpExecutor.Config()
    return config


def test_one_complete_evaluation_runs() -> None:
    evaluation = Evaluation(_config("one"))
    assert evaluation.prepare_plan(run_id="check").run_id == "check"
    receipt = evaluation.run(run_id="run")
    assert receipt.eval_id == "one"
    assert receipt.status == "complete"


def test_runner_executes_independent_evaluations() -> None:
    result = EvaluationRunner.run(
        (_config("baseline"), _config("candidate")),
        run_id_prefix="comparison",
    )
    assert [item.evaluation for item in result.executions] == ["baseline", "candidate"]
    assert result.status == "complete"


def test_runner_rejects_duplicate_evaluation_names() -> None:
    with pytest.raises(ValueError, match="names must be unique"):
        EvaluationRunner.run((_config("same"), _config("same")))


def test_runner_repetitions_are_explicit() -> None:
    result = EvaluationRunner.run((_config("one"),), repetitions=2)
    assert [item.repetition for item in result.executions] == [1, 2]


def test_runner_rejects_non_positive_repetitions() -> None:
    with pytest.raises(ValueError, match="positive"):
        EvaluationRunner.run((_config("one"),), repetitions=0)


def test_runner_default_prefix_and_output_write_receipts(tmp_path: Path) -> None:
    output_dir = tmp_path / "nested" / "receipts"
    result = EvaluationRunner.run((_config("one"),), output_dir=output_dir)
    execution = result.executions[0]
    child_receipt = output_dir / "evaluation-one-r1.json"
    aggregate = output_dir / "evaluation.evaluation.json"

    assert result.evaluation == "evaluation"
    assert result.run_id == "evaluation"
    assert execution.evaluation_run_id == "evaluation"
    assert execution.run_id == "evaluation-one-r1"
    assert execution.evaluation == "one"
    assert execution.repetition == 1
    assert execution.status == "complete"
    assert execution.receipt is not None
    assert execution.receipt.run_id == "evaluation-one-r1"
    assert execution.receipt_ref == str(child_receipt)
    assert child_receipt.is_file()
    assert aggregate.is_file()

    EvaluationRunner.run((_config("one"),), output_dir=output_dir)
    assert aggregate.is_file()


class _BoomExecutor:
    """Campaign executor that fails the evaluation run."""

    class Config(Fig["_BoomExecutor"]):
        pass

    def __init__(self, config: Config) -> None:
        del config

    def execute(
        self,
        eval_run: Evaluation,
        *,
        run_id: str,
        plan: object | None = None,
    ) -> ExecutionResult:
        del eval_run, run_id, plan
        raise RuntimeError("boom")


class _FailedExecutor:
    """Campaign executor that returns a failed result with a reason."""

    class Config(Fig["_FailedExecutor"]):
        pass

    def __init__(self, config: Config) -> None:
        del config

    def execute(
        self,
        eval_run: Evaluation,
        *,
        run_id: str,
        plan: object | None = None,
    ) -> ExecutionResult:
        del eval_run, plan
        return ExecutionResult(
            status="failed",
            failure_reason="panel failed",
            run_id=run_id,
        )


def test_runner_records_receipt_failure_reason(tmp_path: Path) -> None:
    config = _config("one")
    config.executor = _FailedExecutor.Config()
    result = EvaluationRunner.run((config,), output_dir=tmp_path)
    execution = result.executions[0]

    assert execution.status == "failed"
    assert execution.receipt is not None
    assert execution.failure_reason == "panel failed"
    assert execution.receipt.failure_reason == "panel failed"


def test_runner_records_a_failed_evaluation(tmp_path: Path) -> None:
    output_dir = tmp_path / "nested" / "receipts"
    config = _config("one")
    config.executor = _BoomExecutor.Config()
    result = EvaluationRunner.run((config,), output_dir=output_dir)
    execution = result.executions[0]

    assert result.status == "failed"
    assert execution.status == "failed"
    assert execution.evaluation_run_id == "evaluation"
    assert execution.run_id == "evaluation-one-r1"
    assert execution.evaluation == "one"
    assert execution.repetition == 1
    assert execution.receipt is None
    assert execution.receipt_ref == str(output_dir / "evaluation-one-r1.json")
    assert execution.failure_reason == "boom"
    assert (output_dir / "evaluation.evaluation.json").is_file()


def test_evaluation_requires_a_research_subject() -> None:
    config = Evaluation.Config(name="one")
    with pytest.raises(ValueError, match="at least one campaign or benchmark"):
        Evaluation(config)


def test_validation_does_not_execute() -> None:
    plan = Evaluation.validate(_config("one"))
    assert plan.run_id == "validate-one"


def test_benchmark_evaluation_runs_without_a_campaign_executor(tmp_path: Path) -> None:
    config = Evaluation.Config()
    config.name = "bench"
    config.benchmarks["example"] = Benchmark.Config()
    executor = BenchmarkRunExecutor.Config()
    executor.dry_run = True
    config.executor = executor
    receipt = Evaluation(config, output_dir=tmp_path).run(run_id="bench-run")
    assert receipt.status == "dry_run"


def _write(path: Path, value: object) -> Path:
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def _measured_benchmark(tmp_path: Path, *, fail: bool = False) -> Benchmark.Config:
    facts_path = _write(
        tmp_path / "benchmark.json",
        {
            "name": "example",
            "objective": "measure",
            "repo": "test",
            "topic": "example",
            "categories": [
                {
                    "name": "example",
                    "objective": "measure",
                    "panels": [
                        {
                            "name": "panel",
                            "objective": "measure",
                            "cases": [{"case_id": "example-1"}],
                        },
                        {
                            "name": "other",
                            "objective": "measure",
                            "cases": [{"case_id": "example-2"}],
                        },
                    ],
                },
            ],
        },
    )
    executor = FakePanelExecutor.Config()
    executor.fail = fail
    panel = Panel.Config()
    panel.executor = executor
    panel.evaluator = FakePanelEvaluator.Config()
    panel.case_provider = FakeCaseProvider.Config()
    other_executor = FakePanelExecutor.Config()
    other_executor.fail = fail
    other = Panel.Config()
    other.executor = other_executor
    other.evaluator = FakePanelEvaluator.Config()
    benchmark = Benchmark.Config()
    benchmark.facts = facts_path
    benchmark.panels["example/panel"] = panel
    benchmark.panels["example/other"] = other
    return benchmark


def test_evaluation_launches_sagent_without_a_campaign_then_scores_benchmarks(
    tmp_path: Path,
) -> None:
    config = Evaluation.Config()
    config.name = "task"
    config.benchmarks["example"] = _measured_benchmark(tmp_path)
    config.executor = NoOpExecutor.Config()
    receipt = Evaluation(config, output_dir=tmp_path).run(run_id="task-run")
    assert receipt.status == "complete"
    assert receipt.campaign_id == "task"


def test_evaluation_runs_declared_campaigns_then_benchmarks(tmp_path: Path) -> None:
    config = Evaluation.Config()
    config.name = "combo"
    config.campaigns["campaign"] = Campaign.Config(name="campaign")
    config.benchmarks["example"] = _measured_benchmark(tmp_path)
    config.executor = NoOpExecutor.Config()
    receipt = Evaluation(config, output_dir=tmp_path).run(run_id="combo-run")
    assert receipt.status == "complete"


def test_evaluation_panel_selection_applies_with_a_campaign_executor(
    tmp_path: Path,
) -> None:
    config = Evaluation.Config()
    config.name = "combo-live"
    config.campaigns["campaign"] = Campaign.Config(name="campaign")
    benchmark = _measured_benchmark(tmp_path)
    benchmark.selected_panels = ("other",)
    config.benchmarks["example"] = benchmark
    executor = NoOpExecutor.Config()
    executor.status = "complete"
    config.executor = executor
    receipt = Evaluation(config, output_dir=tmp_path).run(run_id="combo-live")
    assert receipt.status == "complete"
    assert [
        key.removeprefix("example:").removesuffix(".score")
        for key in receipt.metrics
        if key.endswith(".score")
    ] == ["example/other"]


def test_merged_campaign_and_benchmark_keep_a_failed_benchmark(
    tmp_path: Path,
) -> None:
    config = Evaluation.Config()
    config.name = "combo-fail"
    config.campaigns["campaign"] = Campaign.Config(name="campaign")
    benchmark = _measured_benchmark(tmp_path)
    benchmark.selected_panels = ("missing",)
    config.benchmarks["example"] = benchmark
    config.executor = NoOpExecutor.Config()
    receipt = Evaluation(config, output_dir=tmp_path).run(run_id="combo-fail")
    assert receipt.status == "failed"


def test_merged_campaign_and_benchmark_keep_an_incomplete_benchmark(
    tmp_path: Path,
) -> None:
    config = Evaluation.Config()
    config.name = "combo-incomplete"
    config.campaigns["campaign"] = Campaign.Config(name="campaign")
    config.benchmarks["example"] = _measured_benchmark(tmp_path, fail=True)
    config.executor = NoOpExecutor.Config()
    receipt = Evaluation(config, output_dir=tmp_path).run(run_id="combo-incomplete")
    assert receipt.status == "incomplete"


def test_evaluation_run_records_prompt_and_input_digests(tmp_path: Path) -> None:
    prompt_path = tmp_path / "prompt.md"
    input_path = tmp_path / "input.json"
    prompt_path.write_text("rendered prompt", encoding="utf-8")
    input_path.write_text("{}", encoding="utf-8")
    prompt = Prompt.Config()
    prompt.blocks["main"] = prompt_path
    config = _config("hashed")
    config.prompt = prompt
    config.inputs = (input_path,)

    receipt = Evaluation(config, output_dir=tmp_path).run(run_id="hashed")

    prompt_sha256 = receipt.provenance["prompt_sha256"]
    prompt_sources = receipt.provenance["prompt_sources"]
    assert isinstance(prompt_sha256, str)
    assert len(prompt_sha256) == 64
    assert prompt_sources == [str(prompt_path)]
    assert receipt.input_digests[input_path.name] == sha256(input_path)


_LIFECYCLE_EVENTS: list[str] = []


class _FakeLifecycle:
    """Lifecycle fake that records requested phases in call order."""

    class Config(Fig["_FakeLifecycle"]):
        pass

    def __init__(self, config: Config) -> None:
        del config

    def preflight(self) -> None:
        _LIFECYCLE_EVENTS.append("preflight")

    def prepare(self) -> None:
        _LIFECYCLE_EVENTS.append("prepare")

    def restore(self) -> None:
        _LIFECYCLE_EVENTS.append("restore")

    def inspect(self) -> None:
        _LIFECYCLE_EVENTS.append("inspect")

    def collect_artifacts(self) -> None:
        _LIFECYCLE_EVENTS.append("collect_artifacts")


class _LifecycleExecutor:
    """Campaign executor that injects a lifecycle without native work."""

    class Config(Fig["_LifecycleExecutor"]):
        lifecycle_phases: tuple[str, ...] = ()
        """Target lifecycle phases requested around native execution."""

        lifecycle_factory: Makeable[_FakeLifecycle] | None = None
        """Optional lifecycle implementation for the selected target."""

    def __init__(self, config: Config) -> None:
        self.lifecycle_phases = config.lifecycle_phases
        self.lifecycle_factory = config.lifecycle_factory

    def lifecycle_for(  # house-ignore[fluent-name] -- Evaluation looks up this lifecycle hook by name.
        self,
        eval_run: Evaluation,
    ) -> _FakeLifecycle | None:
        del eval_run
        if self.lifecycle_factory is None:
            return None
        return self.lifecycle_factory.make()

    def execute(
        self,
        eval_run: Evaluation,
        *,
        run_id: str,
        plan: object | None = None,
    ) -> ExecutionResult:
        del eval_run, plan
        return ExecutionResult(status="complete", run_id=run_id)


def test_evaluation_runs_injected_lifecycle_phases_in_order(tmp_path: Path) -> None:
    _LIFECYCLE_EVENTS.clear()
    executor = _LifecycleExecutor.Config()
    executor.lifecycle_factory = _FakeLifecycle.Config()
    executor.lifecycle_phases = (
        "preflight",
        "prepare",
        "restore",
        "inspect",
        "collect_artifacts",
    )
    config = _config("lifecycle")
    config.executor = executor

    Evaluation(config, output_dir=tmp_path).run(run_id="lifecycle")

    assert _LIFECYCLE_EVENTS == [
        "preflight",
        "prepare",
        "restore",
        "inspect",
        "collect_artifacts",
    ]


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
