"""Configgle recipe for one reusable benchmark topic.

Configgle owns the parts of a benchmark that may be varied between runs:
which factual manifest to bind, which suite or panels this use measures, and
the injected execution adapters. Identity, categories, panels, cases, splits,
provenance, acquisition, and source locks remain plain manifest data loaded
separately with Treekle. This module does not represent a resolved benchmark
or execute one.
"""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field
from pathlib import Path

from configgle import Fig, Makeable

from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    BenchmarkCaseProvider,
    PanelEvaluator,
    PanelExecutor,
)


class Benchmark:
    """Constructed Configgle recipe for one benchmark topic.

    ``Benchmark.Config`` is the user-facing composition layer. The constructed
    object names a factual manifest and the adapters injected for selected
    panels. Factual identity and structure are resolved later by the manifest
    loader.
    """

    class Config(Fig["Benchmark"]):
        facts: Path | None = None
        """Factual benchmark manifest, real or a ``facts.json`` section."""

        panels: MutableMapping[str, Makeable["Panel"]] = field(
            default_factory=dict[str, Makeable["Panel"]],
        )
        """Panel adapter bindings keyed by qualified or local panel identity."""

        suite: str | None = None
        """Optional factual suite this use of the benchmark measures."""

        selected_panels: tuple[str, ...] = ()
        """Optional panel identities to measure; empty means every selected panel."""

    def __init__(self, config: Config) -> None:
        self.facts = config.facts
        self.suite = config.suite
        self.selected_panels = config.selected_panels
        self.panels = {name: item.make() for name, item in config.panels.items()}
        if any(not name.strip() for name in self.panels):
            raise ValueError(
                "benchmark panel binding names must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )


class Panel:
    """Configurable execution binding for one research-substrate panel."""

    class Config(Fig["Panel"]):
        executor: Makeable[PanelExecutor] | None = None
        """Injected case-level or native batch executor."""

        evaluator: Makeable[PanelEvaluator] | None = None
        """Injected case-level or native batch evaluator."""

        case_provider: Makeable[BenchmarkCaseProvider] | None = None
        """Lazy source-backed case materializer for this panel."""

    def __init__(self, config: Config) -> None:
        self.executor = config.executor.make() if config.executor is not None else None
        self.evaluator = (
            config.evaluator.make() if config.evaluator is not None else None
        )
        self.case_provider = (
            config.case_provider.make() if config.case_provider is not None else None
        )


__all__ = ["Benchmark", "Panel"]
