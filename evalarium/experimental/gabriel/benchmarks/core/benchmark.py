"""Configgle recipe for one reusable benchmark.

Each ``Benchmark.Config`` directly owns its typed ``Panel.Config`` definitions
(metadata, case manifests, executor, evaluator, and case provider). An
evaluation attaches its own copy and may slice panels and cases.
"""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field
from pathlib import Path

from configgle import Fig, Makeable
from treekle import PlainTree

from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    BenchmarkCaseProvider,
    BenchmarkEvaluator,
    BenchmarkExecutor,
)
from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
    BenchmarkCase,
    BenchmarkCategory,
    PanelDefinition,
    ResolvedBenchmark,
)


class Benchmark:
    """Constructed catalog recipe for one benchmark."""

    class Config(Fig["Benchmark"]):
        name: str = ""
        """Benchmark name."""

        objective: str = ""
        """Benchmark objective."""

        repo: str = ""
        """Owning repository name."""

        version: str = ""
        """Benchmark version label."""

        panels: MutableMapping[str, Makeable["Panel"]] = field(
            default_factory=dict[str, Makeable["Panel"]],
        )
        """Named panels owned by this benchmark."""

        selected_panels: tuple[str, ...] = ()
        """Panel identities or names to measure. Empty means every panel."""

        cases: tuple[str, ...] = ()
        """Case IDs to measure. Empty means every case on the selected panels."""

    def __init__(self, config: Config) -> None:
        self.name = config.name
        self.objective = config.objective
        self.repo = config.repo
        self.version = config.version
        self.panels = {name: item.make() for name, item in config.panels.items()}
        self.selected_panels = tuple(config.selected_panels)
        self.cases = tuple(config.cases)
        if any(not name.strip() for name in self.panels):
            raise ValueError(
                "benchmark panel names must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )

    def to_resolved_benchmark(self) -> ResolvedBenchmark:
        """Build a ``ResolvedBenchmark`` directly from this Configgle tree.

        Returns:
          resolved: The resolved benchmark definition built from this tree.

        """
        if not self.name.strip():
            raise ValueError(
                "benchmark name must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if not self.panels:
            raise ValueError(
                "benchmark requires at least one panel",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        by_category: dict[str, list[PanelDefinition]] = {}
        for key, panel in self.panels.items():
            prefix, sep, _ = key.partition("/")
            _, _, leaf = key.rpartition("/")
            panel_name = panel.name or leaf
            category = panel.category or (prefix if sep else "default")
            definition = PanelDefinition(
                name=panel_name,
                category=category,
                objective=panel.objective or panel_name,
                cases=tuple(
                    BenchmarkCase(case_id=case_id, panel=panel_name)
                    for case_id in panel.cases
                ),
                case_manifests=tuple(str(path) for path in panel.case_manifests),
                selection=dict(panel.selection),
                metadata=dict(panel.metadata),
            )
            by_category.setdefault(category, []).append(definition)
        return ResolvedBenchmark(
            name=self.name,
            objective=self.objective or self.name,
            repo=self.repo or self.name,
            topic=self.name,
            version=self.version,
            categories=tuple(
                BenchmarkCategory(name=cat, objective=cat, panels=tuple(panels))
                for cat, panels in by_category.items()
            ),
        )


class Panel:
    """Catalog definition and execution binding for one benchmark panel."""

    class Config(Fig["Panel"]):
        name: str = ""
        """Panel name. Empty uses the key in ``Benchmark.Config.panels``."""

        category: str = ""
        """Category owning this panel."""

        objective: str = ""
        """Panel objective."""

        case_manifests: tuple[Path, ...] = ()
        """Paths to ``cases.json`` manifests for this panel."""

        cases: tuple[str, ...] = ()
        """Inline case IDs when no ``case_manifests`` are used."""

        selection: MutableMapping[str, PlainTree] = field(
            default_factory=dict[str, PlainTree],
        )
        """Selection metadata passed to the case provider."""

        metadata: MutableMapping[str, PlainTree] = field(
            default_factory=dict[str, PlainTree],
        )
        """Panel metadata read by executors/evaluators."""

        executor: Makeable[BenchmarkExecutor] | None = None
        """Injected panel executor."""

        evaluator: Makeable[BenchmarkEvaluator] | None = None
        """Injected panel evaluator."""

        case_provider: Makeable[BenchmarkCaseProvider] | None = None
        """Loader for the panel's case identities."""

    def __init__(self, config: Config) -> None:
        self.name = config.name
        self.category = config.category
        self.objective = config.objective
        self.case_manifests = tuple(config.case_manifests)
        self.cases = tuple(config.cases)
        self.selection = dict(config.selection)
        self.metadata = dict(config.metadata)
        self.executor = config.executor.make() if config.executor is not None else None
        self.evaluator = (
            config.evaluator.make() if config.evaluator is not None else None
        )
        self.case_provider = (
            config.case_provider.make() if config.case_provider is not None else None
        )


__all__ = ["Benchmark", "Panel"]
