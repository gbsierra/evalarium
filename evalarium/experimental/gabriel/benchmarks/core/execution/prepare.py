"""Slice panels and cases for a benchmark run."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable

    from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
        BenchmarkCase,
        PanelDefinition,
        ResolvedBenchmark,
    )


def panels_for_benchmark_run(
    definition: ResolvedBenchmark,
    panels: tuple[str, ...] = (),
) -> tuple[PanelDefinition, ...]:
    """Return the panels this evaluation measures.

    Args:
      definition: The resolved benchmark.
      panels: Panel identities to measure. Empty means every panel.

    Returns:
      selected: The named panels, in topic order.

    Raises:
      ValueError: If a named panel is missing, or the selection is empty.

    """
    selected = filter_panels_by_name(definition.panels, panels)
    unknown = sorted(
        set(panels)
        - {panel.identity for panel in selected}
        - {panel.name for panel in selected},
    )
    if unknown:
        raise ValueError("unknown benchmark panels: " + ", ".join(unknown))
    if not selected:
        raise ValueError(
            "benchmark selection contains no panels",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
        )
    return selected


def cases_for_benchmark_run(
    cases: Iterable[BenchmarkCase],
    selected_cases: tuple[str, ...],
) -> tuple[BenchmarkCase, ...]:
    """Return the cases this evaluation measures.

    Args:
      cases: Cases loaded for the selected panels.
      selected_cases: Case IDs to measure. Empty means every loaded case.

    Returns:
      selected: The named cases, in load order.

    Raises:
      ValueError: If a named case is missing from the loaded cases.

    """
    loaded = tuple(cases)
    if not selected_cases:
        return loaded
    known = {case.case_id for case in loaded}
    unknown = sorted(set(selected_cases) - known)
    if unknown:
        raise ValueError("unknown benchmark cases: " + ", ".join(unknown))
    wanted = set(selected_cases)
    return tuple(case for case in loaded if case.case_id in wanted)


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


__all__ = [
    "cases_for_benchmark_run",
    "filter_panels_by_name",
    "panels_for_benchmark_run",
]
