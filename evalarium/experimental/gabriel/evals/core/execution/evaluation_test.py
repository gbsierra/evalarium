from __future__ import annotations

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.evals.core.execution.evaluation import (
    Evaluation,
    EvaluationRunner,
    NoOpExecutor,
)


def _config(name: str) -> Evaluation.Config:
    config = Evaluation.Config()
    config.name = name
    config.objective = "test objective"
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
    assert receipt.status == "dry_run"


def test_runner_executes_independent_evaluations() -> None:
    result = EvaluationRunner.run(
        (_config("baseline"), _config("candidate")),
        run_id_prefix="comparison",
    )
    assert [item.evaluation for item in result.executions] == ["baseline", "candidate"]
    assert result.status == "dry_run"


def test_runner_rejects_duplicate_evaluation_names() -> None:
    with pytest.raises(ValueError, match="names must be unique"):
        EvaluationRunner.run((_config("same"), _config("same")))


def test_runner_repetitions_are_explicit() -> None:
    result = EvaluationRunner.run((_config("one"),), repetitions=2)
    assert [item.repetition for item in result.executions] == [1, 2]


def test_evaluation_requires_a_research_subject() -> None:
    config = Evaluation.Config(name="one", objective="objective")
    with pytest.raises(ValueError, match="at least one campaign or benchmark"):
        Evaluation(config)


def test_validation_does_not_execute() -> None:
    plan = Evaluation.validate(_config("one"))
    assert plan.run_id == "validate-one"
