from __future__ import annotations

from pathlib import Path

import pytest

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
    Category,
    Panel,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.providers import (
    ManifestCaseProvider,
)


def _panel(name: str = "p") -> Panel.Config:
    config = Panel.Config()
    config.name = name
    config.objective = "panel objective"
    return config


def _category(name: str = "c", *panels: Panel.Config) -> Category.Config:
    config = Category.Config()
    config.name = name
    config.objective = "category objective"
    config.panels.extend(panels)
    return config


def _benchmark(name: str = "b", repo: str = "r") -> Benchmark.Config:
    config = Benchmark.Config()
    config.name = name
    config.repo = repo
    config.objective = "benchmark objective"
    return config


@pytest.mark.parametrize("field", ["name", "objective"])
def test_panel_requires_name_and_objective(field: str) -> None:
    config = _panel()
    setattr(config, field, " ")
    with pytest.raises(ValueError, match="panel name and objective must not be empty"):
        config.make()


def test_panel_constructs_injected_case_provider() -> None:
    config = _panel()
    config.manifest = Path("panel.json")
    config.case_provider = ManifestCaseProvider.Config()

    panel = config.make()

    assert isinstance(panel.case_provider, ManifestCaseProvider)
    assert (panel.name, panel.manifest, panel.objective) == (
        "p",
        Path("panel.json"),
        "panel objective",
    )


@pytest.mark.parametrize("field", ["name", "objective"])
def test_category_requires_name_and_objective(field: str) -> None:
    config = _category()
    setattr(config, field, " ")
    with pytest.raises(ValueError, match="category name and objective"):
        config.make()


def test_category_panel_names_are_unique() -> None:
    with pytest.raises(ValueError, match="category panel names must be unique"):
        _category("c", _panel(), _panel()).make()


@pytest.mark.parametrize("field", ["name", "repo", "objective"])
def test_benchmark_requires_name_repo_and_objective(field: str) -> None:
    config = _benchmark()
    setattr(config, field, " ")
    with pytest.raises(ValueError, match="benchmark name, repo, and objective"):
        config.make()


def test_benchmark_constructs_categories() -> None:
    config = _benchmark()
    config.acquisition = Path("acquisition.json")
    config.provenance_manifest = Path("provenance.json")
    config.categories.append(_category("c", _panel("p")))

    benchmark = config.make()

    assert (benchmark.name, benchmark.repo, benchmark.objective) == (
        "b",
        "r",
        "benchmark objective",
    )
    assert (benchmark.acquisition, benchmark.provenance_manifest) == (
        Path("acquisition.json"),
        Path("provenance.json"),
    )
    assert [category.name for category in benchmark.categories] == ["c"]
