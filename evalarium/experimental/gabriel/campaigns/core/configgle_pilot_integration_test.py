"""End-to-end tests for the Phase 1 Configgle + Treekle pilot."""
# pyright: reportAny=false, reportExplicitAny=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

import json

from configgle import Fig, traverse
from treekle import from_plain, to_plain

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition import Prompt
from evalarium.experimental.gabriel.campaigns.core.evidence.receipts import (
    load_receipts,
)
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.launch import main
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.results import (
    ExecutionResult,
)
from evalarium.experimental.gabriel.evals.core import (
    Evaluation,
    TreatmentSpec,
)
from evalarium.experimental.gabriel.evals.catalog.systemone_aircopbench.experiments import (
    baseline,
    systemone,
)
from evalarium.experimental.gabriel.evals.catalog.systemone_aircopbench.runner.deployment import (
    systemone_aircopbench,
)
from evalarium.experimental.gabriel.shared.runtime import (
    ExecutionBudget,
    RuntimeBinding,
    TrackinizerTarget,
)


if TYPE_CHECKING:
    from pathlib import Path


class FakeExecutor:
    """Minimal injectable executor for E2E tests (no monkeypatching)."""

    class Config(Fig["FakeExecutor"]):
        score: float = 0.75
        """Synthetic primary_score returned by this fake run."""

    def __init__(self, config: Config) -> None:
        self.score = config.score

    def execute(self, eval_run: Evaluation, *, run_id: str) -> ExecutionResult:
        del run_id
        return ExecutionResult(
            status="completed",
            metrics={"primary_score": self.score},
            native_ids={"target": eval_run.treatment.target_name or ""},
        )


def test_default_sagent_model_is_unset() -> None:
    cfg = baseline()
    sagent = cfg.make().runtime.sagent
    assert sagent.model_provider is None
    assert sagent.model is None


def test_slots_reject_unknown_field_typos() -> None:
    cfg = baseline()
    with pytest.raises(AttributeError):
        cfg.primary_metrc = "typo"  # pyright: ignore[reportAttributeAccessIssue] -- Deliberately test a rejected typo.  # ty: ignore[missing-attribute] -- Deliberately test a rejected typo.  # pyrefly: ignore[missing-attribute] -- Deliberately test a rejected typo.


def test_budget_finalize_normalizes_duration_strings() -> None:
    cfg = ExecutionBudget.Config()
    cfg.max_duration_seconds = "8m"
    finalized = cfg.finalized()
    assert finalized.max_duration_seconds == 480.0

    cfg2 = ExecutionBudget.Config()
    cfg2.max_duration_seconds = "1:30"
    assert cfg2.finalized().max_duration_seconds == 90.0


def test_udiff_highlights_treatment_delta_only() -> None:
    diff = baseline().udiff(systemone(), mode="fields")
    assert "systemone" in diff
    assert "treatment.name" in diff or "treatment" in diff


def test_treekle_roundtrip_preserves_types_paths_and_callables() -> None:
    cfg = systemone()
    plain = to_plain(cfg, dialect="json")
    encoded = json.dumps(plain)
    decoded = json.loads(encoded)
    rebuilt = from_plain(decoded, Evaluation.Config, allow_imports=True)

    assert isinstance(rebuilt.runtime, RuntimeBinding.Config)
    sys1_target = rebuilt.runtime.targets["systemone"]
    assert isinstance(sys1_target, TrackinizerTarget.Config)
    assert sys1_target.deployment is systemone_aircopbench

    assert isinstance(rebuilt.prompt, Prompt.Config)
    assert rebuilt.prompt.name == "research-swarm.v1"
    rebuilt_campaign = rebuilt.campaigns["aircopbench"]
    assert rebuilt_campaign is not None
    original_campaign = cfg.campaigns["aircopbench"]
    assert original_campaign is not None
    rebuilt_prompt = rebuilt_campaign.make().prompt
    original_prompt = original_campaign.make().prompt
    assert isinstance(rebuilt_prompt, Prompt)
    assert isinstance(original_prompt, Prompt)
    assert rebuilt_prompt.name == original_prompt.name
    assert rebuilt_prompt.sources == original_prompt.sources


def test_traverse_swaps_budget_for_sweeps() -> None:
    cfg = baseline()
    matches = list(traverse(cfg, ExecutionBudget.Config))
    assert len(matches) == 1
    new_budget = ExecutionBudget.Config()
    new_budget.max_duration_seconds = 120
    new_budget.max_cost_usd = 1.0
    matches[0].replace(new_budget)
    assert cfg.make().budget.max_duration_seconds == 120.0
    assert cfg.make().budget.max_cost_usd == 1.0


def test_injectable_executor_emits_standard_receipt(tmp_path: Path) -> None:
    cfg = systemone()
    cfg.executor = cast(Any, FakeExecutor.Config())
    assert isinstance(cfg.executor, FakeExecutor.Config)
    cfg.executor.score = 0.88
    cfg.output_dir = tmp_path

    receipt = cfg.make().run(run_id="sys1-test-1")
    assert receipt.status == "completed"
    assert receipt.eval_id == "systemone-aircopbench"
    assert receipt.treatment == "systemone"
    assert receipt.metrics["primary_score"] == 0.88
    assert "sagent_model" not in receipt.provenance
    assert "config" in receipt.provenance

    loaded = load_receipts(tmp_path)
    assert len(loaded) == 1
    assert loaded[0].run_id == "sys1-test-1"


def test_invalid_target_selection_raises_in_init() -> None:
    cfg = baseline()
    assert isinstance(cfg.treatments[0], TreatmentSpec.Config)
    cfg.treatments[0].target_name = "does-not-exist"
    with pytest.raises(ValueError, match="unknown target"):
        cfg.make()


def test_cli_launch_with_override_writes_receipt_and_report(tmp_path: Path) -> None:
    exit_code = main(
        [
            "evalarium.experimental.gabriel.evals.catalog.systemone_aircopbench.experiments.systemone",
            "--override",
            "budget.max_cost_usd=2.5",
            "--override",
            "budget.max_duration_seconds=900",
            "--output-dir",
            str(tmp_path),
            "--run-id",
            "cli-smoke-1",
        ],
    )
    assert exit_code == 0

    receipt_path = tmp_path / "cli-smoke-1.json"
    assert receipt_path.is_file()

    payload = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert payload["schema"] == "rekursiv.run_receipt.v1"
    assert payload["status"] == "dry_run"
    assert payload["provenance"]["config"]["budget"]["max_cost_usd"] == 2.5
    assert payload["provenance"]["config"]["budget"]["max_duration_seconds"] == 900



if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
