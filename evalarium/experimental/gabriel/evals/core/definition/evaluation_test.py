"""Tests for the evaluation Configgle definition."""

from __future__ import annotations

from typing import TYPE_CHECKING

from configgle import traverse
from treekle import json_dumps, json_loads

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.evals.core.definition.evaluation import Evaluation
from evalarium.experimental.gabriel.shared.prompts import Prompt, PromptBlock
from evalarium.experimental.gabriel.shared.runtime import (
    EvaluationRuntime,
    ExecutionBudget,
    TrackinizerGraph,
)


if TYPE_CHECKING:
    from pathlib import Path


def _prompt(path: Path) -> Prompt.Config:
    prompt = Prompt.Config()
    block = PromptBlock.Config()
    block.path = path
    prompt.blocks["main"] = block
    return prompt


def _evaluation(tmp_path: Path) -> Evaluation.Config:
    campaign_prompt = tmp_path / "campaign.md"
    evaluation_prompt = tmp_path / "evaluation.md"
    campaign_prompt.write_text("campaign", encoding="utf-8")
    evaluation_prompt.write_text("evaluation", encoding="utf-8")

    campaign = Campaign.Config()
    campaign.name = "campaign"
    campaign.prompt = _prompt(campaign_prompt)

    target = TrackinizerGraph.Config()
    target.name = "baseline"

    evaluation = Evaluation.Config()
    evaluation.name = "roundtrip"
    evaluation.objective = "Preserve the complete evaluation definition."
    evaluation.campaigns["campaign"] = campaign
    evaluation.prompt = _prompt(evaluation_prompt)
    runtime = evaluation.runtime
    assert isinstance(runtime, EvaluationRuntime.Config)
    runtime.target = target
    return evaluation


def test_evaluation_config_rejects_unknown_fields() -> None:
    evaluation = Evaluation.Config()
    with pytest.raises(AttributeError):
        evaluation.primary_metrc = "typo"  # pyright: ignore[reportAttributeAccessIssue] -- Deliberately test a rejected typo.  # pyrefly: ignore[missing-attribute] -- Deliberately test a rejected typo.


def test_treekle_roundtrip_preserves_evaluation_config(tmp_path: Path) -> None:
    evaluation = _evaluation(tmp_path)
    rebuilt = json_loads(
        json_dumps(evaluation, target=Evaluation.Config),
        Evaluation.Config,
        allow_imports=True,
    )

    assert isinstance(rebuilt.runtime, EvaluationRuntime.Config)
    target = rebuilt.runtime.target
    assert isinstance(target, TrackinizerGraph.Config)
    prompt = rebuilt.prompt
    original_prompt = evaluation.prompt
    assert isinstance(prompt, Prompt.Config)
    assert isinstance(original_prompt, Prompt.Config)
    assert tuple(prompt.blocks) == tuple(original_prompt.blocks)
    rebuilt_campaign = rebuilt.campaigns["campaign"].make()
    original_campaign = evaluation.campaigns["campaign"].make()
    assert rebuilt_campaign.prompt is not None
    assert original_campaign.prompt is not None
    assert tuple(block.path for block in rebuilt_campaign.prompt.blocks) == tuple(
        block.path for block in original_campaign.prompt.blocks
    )


def test_traverse_replaces_the_evaluation_budget() -> None:
    evaluation = Evaluation.Config()
    evaluation.name = "budget"
    evaluation.objective = "Swap the budget."
    matches = list(traverse(evaluation, ExecutionBudget.Config))
    assert len(matches) == 1
    replacement = ExecutionBudget.Config()
    replacement.max_duration_seconds = 120
    replacement.max_cost_usd = 1.0
    matches[0].replace(replacement)

    runtime = evaluation.runtime
    assert isinstance(runtime, EvaluationRuntime.Config)
    budget = runtime.budget
    assert isinstance(budget, ExecutionBudget.Config)
    assert budget.max_duration_seconds == 120
    assert budget.max_cost_usd == 1.0


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
