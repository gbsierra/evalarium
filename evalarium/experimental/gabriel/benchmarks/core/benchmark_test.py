from __future__ import annotations

from pathlib import Path

import pytest

from evalarium.experimental.gabriel.benchmarks.core.benchmark import (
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


def test_benchmark_constructs_panels() -> None:
    panel = Panel.Config()
    panel.name = "p"
    panel.category = "c"
    panel.case_provider = ManifestCaseProvider.Config()
    config = Benchmark.Config()
    config.name = "b"
    config.repo = "r"
    config.panels["c/p"] = panel

    benchmark = config.make()

    assert (benchmark.name, benchmark.repo) == ("b", "r")
    assert list(benchmark.panels) == ["c/p"]
    assert isinstance(
        benchmark.panels["c/p"].case_provider,
        ManifestCaseProvider,
    )
    resolved = benchmark.to_resolved_benchmark()
    assert [item.identity for item in resolved.panels] == ["c/p"]
    assert benchmark.selected_panels == ()
    assert benchmark.cases == ()


def test_benchmark_keeps_the_evaluation_panel_and_case_slice() -> None:
    config = Benchmark.Config()
    config.name = "b"
    config.selected_panels = ("c/p",)
    config.cases = ("a",)

    benchmark = config.make()

    assert benchmark.selected_panels == ("c/p",)
    assert benchmark.cases == ("a",)


def test_benchmark_panel_names_must_not_be_empty() -> None:
    config = Benchmark.Config()
    config.panels[" "] = Panel.Config()

    with pytest.raises(ValueError, match="panel names must not be empty"):
        config.make()


def test_to_resolved_benchmark_requires_name_and_panels() -> None:
    with pytest.raises(ValueError, match="benchmark name must not be empty"):
        Benchmark.Config().make().to_resolved_benchmark()
    config = Benchmark.Config()
    config.name = "b"
    with pytest.raises(ValueError, match="requires at least one panel"):
        config.make().to_resolved_benchmark()


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
