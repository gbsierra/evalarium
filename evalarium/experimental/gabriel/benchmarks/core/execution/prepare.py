"""Prepare a made benchmark recipe for a run.

The Configgle recipe names a factual manifest, a suite or panel selection, and
panel adapters. This module loads those facts and applies the selection.
``run_benchmark()`` then executes the selected panels.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from evalarium.experimental.gabriel.benchmarks.core.manifest.loaders import (
    load_benchmark,
)


if TYPE_CHECKING:
    from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
        Benchmark,
    )
    from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
        PanelDefinition,
        ResolvedBenchmark,
    )


def load_benchmark_from_config(topic: Benchmark) -> ResolvedBenchmark:
    """Resolve a Configgle benchmark recipe against its factual manifest.

    Configgle owns adapter bindings. Identity, categories, panels, and
    provenance remain Treekle-loaded facts.

    Args:
      topic: The Configgle topic to materialize.

    Returns:
      benchmark: The factual benchmark named by the recipe.

    Raises:
      ValueError: If the recipe declares no facts path, or a panel binding
        names a panel the facts do not declare.

    """
    if topic.facts is None:
        raise ValueError("benchmark must declare a factual manifest")
    definition = load_benchmark(Path(topic.facts))
    known = {panel.identity for panel in definition.panels} | {
        panel.name for panel in definition.panels
    }
    unknown = sorted(name for name in topic.panels if name not in known)
    if unknown:
        raise ValueError(
            "benchmark binds unknown panels: " + ", ".join(unknown),
        )
    return definition


def panels_for_benchmark_run(
    topic: Benchmark,
    definition: ResolvedBenchmark,
) -> tuple[PanelDefinition, ...]:
    """Return the panels selected by this benchmark use.

    Args:
      topic: The made Configgle recipe.
      definition: The resolved facts for that recipe.

    Returns:
      panels: The suite and selected-panel subset, in fact order.

    Raises:
      ValueError: If the named suite is unknown, or the selection is empty.

    """
    selected = definition.panels
    if topic.suite is not None:
        suite = next(
            (item for item in definition.suites if item.name == topic.suite),
            None,
        )
        if suite is None:
            raise ValueError(f"unknown benchmark suite: {topic.suite!r}")
        selected = filter_panels_by_name(selected, suite.panels)
    selected = filter_panels_by_name(selected, topic.selected_panels)
    if not selected:
        raise ValueError(
            "benchmark selection contains no panels",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
        )
    return selected


def filter_panels_by_name(
    panels: tuple[PanelDefinition, ...],
    names: tuple[str, ...],
) -> tuple[PanelDefinition, ...]:
    """Return the panels named by identity or name; all when none are named."""
    if not names:
        return panels
    return tuple(
        panel for panel in panels if panel.identity in names or panel.name in names
    )


__all__ = ["load_benchmark_from_config", "panels_for_benchmark_run"]
