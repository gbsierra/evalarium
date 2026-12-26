from __future__ import annotations

from typing import TYPE_CHECKING

import json

import pytest

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
    Panel,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.prepare import (
    load_benchmark_from_config,
    panels_for_benchmark_run,
)
from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
    ProvenanceEntry,
)


if TYPE_CHECKING:
    from pathlib import Path

    from treekle import PlainTree


def _write(path: Path, data: PlainTree) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _topic(tmp_path: Path) -> Benchmark.Config:
    _write(
        tmp_path / "facts.json",
        {
            "name": "t",
            "objective": "to",
            "repo": "r",
            "topic": "t",
            "version": "0.1",
            "categories": [
                {
                    "name": "c",
                    "objective": "co",
                    "panels": [
                        {"name": "p", "objective": "p objective"},
                        {"name": "q", "objective": "q objective"},
                    ],
                    "provenance_refs": ["a"],
                    "metadata": {"k": 1},
                },
            ],
            "provenance": [{"id": "a", "kind": "k", "name": "n"}],
            "suites": [{"name": "smoke", "panels": ["c/p"]}],
        },
    )
    topic = Benchmark.Config()
    topic.facts = tmp_path / "facts.json"
    topic.panels["c/p"] = Panel.Config()
    return topic


def test_load_benchmark_from_config_loads_facts(tmp_path: Path) -> None:
    benchmark = load_benchmark_from_config(_topic(tmp_path).make())

    assert (benchmark.name, benchmark.repo, benchmark.topic) == ("t", "r", "t")
    assert [panel.identity for panel in benchmark.panels] == ["c/p", "c/q"]
    (category,) = benchmark.categories
    assert (category.name, category.objective, category.provenance_refs) == (
        "c",
        "co",
        ("a",),
    )
    assert category.metadata == {"k": 1}
    assert category.panels == benchmark.panels
    assert benchmark.provenance == (ProvenanceEntry(id="a", kind="k", name="n"),)


def test_a_topic_needs_a_factual_manifest() -> None:
    with pytest.raises(ValueError, match="must declare a factual manifest"):
        load_benchmark_from_config(Benchmark.Config().make())


def test_a_topic_needs_panels(tmp_path: Path) -> None:
    _write(tmp_path / "facts.json", {"name": "t", "objective": "to"})
    config = Benchmark.Config()
    config.facts = tmp_path / "facts.json"

    with pytest.raises(ValueError, match="requires at least one panel"):
        load_benchmark_from_config(config.make())


def test_a_topic_rejects_unknown_panel_bindings(tmp_path: Path) -> None:
    config = _topic(tmp_path)
    config.panels["missing"] = Panel.Config()

    with pytest.raises(ValueError, match="binds unknown panels: missing"):
        load_benchmark_from_config(config.make())


def test_panels_for_benchmark_run_defaults_to_every_panel(tmp_path: Path) -> None:
    benchmark = _topic(tmp_path).make()
    definition = load_benchmark_from_config(benchmark)

    assert [
        panel.identity for panel in panels_for_benchmark_run(benchmark, definition)
    ] == [
        "c/p",
        "c/q",
    ]


def test_panels_for_benchmark_run_applies_suite_then_selected_panels(
    tmp_path: Path,
) -> None:
    config = _topic(tmp_path)
    config.suite = "smoke"
    config.selected_panels = ("c/p",)
    benchmark = config.make()

    assert [
        panel.identity
        for panel in panels_for_benchmark_run(
            benchmark,
            load_benchmark_from_config(benchmark),
        )
    ] == [
        "c/p",
    ]


def test_an_unknown_suite_is_refused(tmp_path: Path) -> None:
    config = _topic(tmp_path)
    config.suite = "missing"
    benchmark = config.make()

    with pytest.raises(ValueError, match="unknown benchmark suite"):
        panels_for_benchmark_run(benchmark, load_benchmark_from_config(benchmark))


def test_an_empty_panel_selection_is_refused(tmp_path: Path) -> None:
    config = _topic(tmp_path)
    config.selected_panels = ("missing",)
    benchmark = config.make()

    with pytest.raises(ValueError, match="contains no panels"):
        panels_for_benchmark_run(benchmark, load_benchmark_from_config(benchmark))


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
