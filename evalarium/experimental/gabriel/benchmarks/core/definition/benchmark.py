"""Configgle composition for one reusable benchmark topic.

Configgle owns the parts of a benchmark that may be composed or varied between
runs: repository/topic identity, categories, panels, and injected execution
adapters. Factual cases, splits, provenance, and source locks remain plain
manifest data loaded separately with Treekle. Evaluation owns panel and split
selection.
"""

from __future__ import annotations

from collections.abc import MutableSequence
from dataclasses import field
from pathlib import Path

from configgle import Fig, Makeable

from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    BenchmarkCaseProvider,
    PanelEvaluator,
    PanelExecutor,
)


class Benchmark:
    """One holistic benchmark topic owned by one Rekursiv repository."""

    class Config(Fig["Benchmark"]):
        name: str = ""
        """Stable benchmark/topic identifier within the owning repo."""

        repo: str = ""
        """Owning Rekursiv repository identifier."""

        objective: str = ""
        """Holistic capability question measured by this benchmark."""

        version: str = "0.1"
        """Version of the benchmark composition contract."""

        status: str = "experimental"
        """Lifecycle status of the benchmark."""

        acquisition: Path | None = None
        """Plain acquisition manifest for external inputs."""

        provenance_manifest: Path | None = None
        """Plain provenance manifest for source lineage."""

        categories: MutableSequence[Makeable["Category"]] = field(
            default_factory=list[Makeable["Category"]],
        )
        """Capability categories composed by this benchmark."""

    def __init__(self, config: Config) -> None:
        if (
            not config.name.strip()
            or not config.repo.strip()
            or not config.objective.strip()
        ):
            raise ValueError(
                "benchmark name, repo, and objective must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.name = config.name
        self.repo = config.repo
        self.objective = config.objective
        self.version = config.version
        self.status = config.status
        self.acquisition = config.acquisition
        self.provenance_manifest = config.provenance_manifest
        self.categories = tuple(item.make() for item in config.categories)
        category_names = [category.name for category in self.categories]
        if len(category_names) != len(set(category_names)):
            raise ValueError(
                "benchmark category names must be unique",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )


class Category:
    """Capability category composed from reusable panel configurations."""

    class Config(Fig["Category"]):
        name: str = ""
        """Stable category identifier within its benchmark."""

        objective: str = ""
        """Capability question shared by this category's panels."""

        manifest: Path | None = None
        """Plain category manifest containing panel facts and provenance refs."""

        panels: MutableSequence[Makeable["Panel"]] = field(
            default_factory=list[Makeable["Panel"]],
        )
        """Panel configurations owned by this category."""

    def __init__(self, config: Config) -> None:
        if not config.name.strip() or not config.objective.strip():
            raise ValueError(
                "category name and objective must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.name = config.name
        self.objective = config.objective
        self.manifest = config.manifest
        self.panels = tuple(item.make() for item in config.panels)
        panel_names = [panel.name for panel in self.panels]
        if len(panel_names) != len(set(panel_names)):
            raise ValueError(
                "category panel names must be unique",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )


class Panel:
    """Configurable execution binding for one research-substrate panel."""

    class Config(Fig["Panel"]):
        name: str = ""
        """Stable panel identifier within its category."""

        manifest: Path | None = None
        """Plain panel manifest containing factual substrate metadata."""

        objective: str = ""
        """Capability question measured by this panel."""

        executor: Makeable[PanelExecutor] | None = None
        """Injected case-level or native batch executor."""

        evaluator: Makeable[PanelEvaluator] | None = None
        """Injected case-level or native batch evaluator."""

        case_provider: Makeable[BenchmarkCaseProvider] | None = None
        """Lazy source-backed case materializer for this panel."""

    def __init__(self, config: Config) -> None:
        if not config.name.strip() or not config.objective.strip():
            raise ValueError(
                "panel name and objective must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.name = config.name
        self.manifest = config.manifest
        self.objective = config.objective
        self.executor = config.executor.make() if config.executor is not None else None
        self.evaluator = (
            config.evaluator.make() if config.evaluator is not None else None
        )
        self.case_provider = (
            config.case_provider.make() if config.case_provider is not None else None
        )


__all__ = ["Benchmark", "Category", "Panel"]
