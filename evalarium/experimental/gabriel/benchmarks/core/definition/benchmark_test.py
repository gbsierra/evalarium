from __future__ import annotations

from pathlib import Path

import pytest

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
    Panel,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.providers import (
    ManifestCaseProvider,
)


def test_panel_constructs_injected_case_provider() -> None:
    config = Panel.Config()
    config.case_provider = ManifestCaseProvider.Config()

    panel = config.make()

    assert isinstance(panel.case_provider, ManifestCaseProvider)
    assert panel.executor is None
    assert panel.evaluator is None


def test_benchmark_constructs_panel_bindings() -> None:
    panel = Panel.Config()
    panel.case_provider = ManifestCaseProvider.Config()
    config = Benchmark.Config()
    config.facts = Path("facts.json")
    config.panels["c/p"] = panel

    benchmark = config.make()

    assert benchmark.facts == Path("facts.json")
    assert benchmark.suite is None
    assert benchmark.selected_panels == ()
    assert list(benchmark.panels) == ["c/p"]
    assert isinstance(benchmark.panels["c/p"].case_provider, ManifestCaseProvider)


def test_benchmark_panel_binding_names_must_not_be_empty() -> None:
    config = Benchmark.Config()
    config.panels[" "] = Panel.Config()

    with pytest.raises(ValueError, match="panel binding names must not be empty"):
        config.make()
