"""Sidecar tests for the WebMainBench library executor and evaluator."""

from __future__ import annotations

from typing import TYPE_CHECKING

from evalarium.experimental.gabriel.benchmarks.catalog.wesearch.web_knowledge_access.native import (
    WebMainBenchEvaluator,
    WebMainBenchExecutor,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    BenchmarkExecutionResult,
)
from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
    BenchmarkCase,
    PanelDefinition,
)


if TYPE_CHECKING:
    import pytest


def test_executor_reports_unavailable_when_panel_has_no_cases() -> None:
    panel = PanelDefinition(name="webmainbench", objective="extract page text")
    result = WebMainBenchExecutor(WebMainBenchExecutor.Config()).execute_panel(
        panel=panel,
        cases=(),
        candidate={},
        runtime={},
    )
    assert result.status == "unavailable"
    assert result.failure_reason == "panel declares no runnable cases"


def test_executor_reports_unavailable_when_local_assets_are_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing_asset(*_relative: str) -> None:
        del _relative

    def skip_download(component: str) -> None:
        del component

    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.web_knowledge_access.native.ensure_component_assets",
        skip_download,
    )
    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.web_knowledge_access.native.find_asset",
        missing_asset,
    )
    panel = PanelDefinition(name="webmainbench", objective="extract page text")
    case = BenchmarkCase(case_id="page-1", panel="webmainbench")
    result = WebMainBenchExecutor(WebMainBenchExecutor.Config()).execute_panel(
        panel=panel,
        cases=(case,),
        candidate={},
        runtime={},
    )
    assert result.status == "unavailable"
    assert (
        result.failure_reason == "local WebMainBench inputs or gold are not available"
    )


def test_executor_reports_unavailable_when_download_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_download(component: str) -> None:
        del component
        raise OSError("offline")

    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.web_knowledge_access.native.ensure_component_assets",
        fail_download,
    )
    panel = PanelDefinition(name="webmainbench", objective="extract page text")
    case = BenchmarkCase(case_id="page-1", panel="webmainbench")
    result = WebMainBenchExecutor(WebMainBenchExecutor.Config()).execute_panel(
        panel=panel,
        cases=(case,),
        candidate={},
        runtime={},
    )
    assert result.status == "unavailable"
    assert result.failure_reason == "WebMainBench assets are not available: offline"


def test_evaluator_scores_declared_extraction_row() -> None:
    panel = PanelDefinition(name="webmainbench", objective="extract page text")
    case = BenchmarkCase(case_id="page-1", panel="webmainbench")
    execution = BenchmarkExecutionResult(
        status="complete",
        output={
            "cases": [
                {
                    "case_id": "page-1",
                    "metrics": {"token_f1": 0.8, "char_similarity": 0.7},
                },
            ],
        },
    )
    results = WebMainBenchEvaluator(WebMainBenchEvaluator.Config()).evaluate_panel(
        panel=panel,
        cases=(case,),
        execution=execution,
    )
    assert results[0].validity == "valid"
    assert results[0].metrics["token_f1"] == 0.8
    assert results[0].metrics["char_similarity"] == 0.7


def test_evaluator_marks_omitted_case_unavailable() -> None:
    panel = PanelDefinition(name="webmainbench", objective="extract page text")
    case = BenchmarkCase(case_id="page-1", panel="webmainbench")
    execution = BenchmarkExecutionResult(
        status="unavailable",
        failure_reason="local WebMainBench inputs or gold are not available",
        output={"cases": []},
    )
    results = WebMainBenchEvaluator(WebMainBenchEvaluator.Config()).evaluate_panel(
        panel=panel,
        cases=(case,),
        execution=execution,
    )
    assert results[0].status == "unavailable"
    assert results[0].validity == "invalid"
    assert results[0].failure_reason == (
        "local WebMainBench inputs or gold are not available"
    )


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
