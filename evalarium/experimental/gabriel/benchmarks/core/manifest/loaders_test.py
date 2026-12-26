from __future__ import annotations

from typing import TYPE_CHECKING

import json

from treekle import ReadError

import pytest

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
    Panel,
)
from evalarium.experimental.gabriel.benchmarks.core.manifest.loaders import (
    load_benchmark,
    load_benchmark_from_config,
    load_case_manifest,
    load_provenance_manifest,
)
from evalarium.experimental.gabriel.benchmarks.core.manifest.models import (
    CaseSource,
    ProvenanceEntry,
    SubstrateReference,
)


if TYPE_CHECKING:
    from pathlib import Path

    from treekle import PlainTree


def _write(path: Path, data: PlainTree) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _panel(name: str = "p") -> dict[str, PlainTree]:
    return {"name": name, "objective": f"{name} objective"}


def test_load_benchmark_reads_nested_categories(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "facts.json",
        {
            "name": "web_knowledge_access",
            "objective": "measure extraction",
            "repo": "wesearch",
            "topic": "web_knowledge_access",
            "categories": [
                {
                    "name": "retrieval",
                    "objective": "extract text",
                    "panels": [
                        {
                            "name": "webmainbench",
                            "objective": "extract main content",
                            "case_manifests": [
                                "categories/retrieval/panels/webmainbench/cases.json",
                            ],
                            "substrates": [
                                {"owner": "opendatalab", "name": "WebMainBench"},
                            ],
                        },
                    ],
                },
            ],
        },
    )

    benchmark = load_benchmark(path)

    assert (benchmark.repo, benchmark.topic) == ("wesearch", "web_knowledge_access")
    (category,) = benchmark.categories
    (panel,) = benchmark.panels
    assert category.panels == benchmark.panels
    assert panel.identity == "retrieval/webmainbench"
    assert panel.manifest_path == path
    assert panel.case_manifests == (
        "categories/retrieval/panels/webmainbench/cases.json",
    )
    assert panel.substrates == (
        SubstrateReference(owner="opendatalab", name="WebMainBench"),
    )


def test_load_benchmark_reads_top_level_panels(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "facts.json",
        {
            "name": "b",
            "objective": "o",
            "panels": [_panel()],
        },
    )

    (panel,) = load_benchmark(path).panels
    assert panel.name == "p"
    assert panel.manifest_path == path


def test_a_minimal_benchmark_is_rejected_without_panels(tmp_path: Path) -> None:
    path = _write(tmp_path / "facts.json", {"name": "b", "objective": "o"})

    with pytest.raises(ValueError, match="at least one panel"):
        load_benchmark(path)


def test_load_benchmark_rejects_unknown_fields(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "facts.json",
        {"name": "b", "objective": "o", "panels": [_panel()], "unknown": True},
    )

    with pytest.raises(ReadError, match="unknown field"):
        load_benchmark(path)


def test_load_benchmark_rejects_a_non_json_file(tmp_path: Path) -> None:
    path = tmp_path / "facts.yaml"
    path.write_text("name: b", encoding="utf-8")

    with pytest.raises(ValueError, match="non-JSON"):
        load_benchmark(path)


def test_a_missing_manifest_is_not_found(tmp_path: Path) -> None:
    path = tmp_path / "absent" / "facts.json"

    with pytest.raises(FileNotFoundError):
        load_benchmark(path)


def test_load_case_manifest_reads_its_sources(tmp_path: Path) -> None:
    source = {"path": "p", "id_field": "id", "split": "dev", "expected_count": 2}
    path = _write(
        tmp_path / "cases.json",
        {
            "schema": "rekursiv.case_manifest.v1",
            "name": "n",
            "benchmark": "b",
            "revision": "r",
            "sources": [source],
            "granularity": "row",
            "provenance_refs": ["x"],
        },
    )

    manifest = load_case_manifest(path)

    assert manifest.sources == (
        CaseSource(path="p", id_field="id", split="dev", expected_count=2),
    )
    assert (manifest.granularity, manifest.provenance_refs) == ("row", ("x",))


def test_load_provenance_manifest_reads_facts_entries(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "facts.json",
        {"provenance": [{"id": "a", "kind": "k", "name": "n"}]},
    )

    assert load_provenance_manifest(path) == (
        ProvenanceEntry(id="a", kind="k", name="n"),
    )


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
                    "panels": [_panel()],
                    "provenance_refs": ["a"],
                    "metadata": {"k": 1},
                },
            ],
            "provenance": [{"id": "a", "kind": "k", "name": "n"}],
        },
    )
    topic = Benchmark.Config()
    topic.facts = tmp_path / "facts.json"
    topic.panels["c/p"] = Panel.Config()
    return topic


def test_load_benchmark_from_config_loads_facts(tmp_path: Path) -> None:
    benchmark = load_benchmark_from_config(_topic(tmp_path).make())

    assert (benchmark.name, benchmark.repo, benchmark.topic) == ("t", "r", "t")
    assert [panel.identity for panel in benchmark.panels] == ["c/p"]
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


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
