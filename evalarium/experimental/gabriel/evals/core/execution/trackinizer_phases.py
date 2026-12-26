"""Run the Trackinizer phases an evaluation requested."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import inspect

from treekle import PlainTree, from_plain


if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from evalarium.experimental.gabriel.shared.lib.records import PlainRecord


TRACKINIZER_PHASES: Final = (
    "preflight",
    "prepare",
    "restore",
    "inspect",
    "collect_artifacts",
)


def run_trackinizer_phases(  # pragma: no cover -- live campaign Trackinizer boundary.
    adapter: object | None,
    phases: Sequence[str],
    *,
    evidence_dir: Path | None = None,
) -> dict[str, PlainRecord]:
    """Run explicitly requested Trackinizer phases.

    A requested phase must be implemented by the selected Trackinizer adapter.
    An unrequested phase is never inferred or called.

    Args:
      adapter: The Trackinizer adapter; each phase is its method of that name.
      phases: The phases to run, in order.
      evidence_dir: Where phases write evidence files; created when given.

    Returns:
      evidence: Each phase's returned evidence, by phase; a phase that returns
        ``None`` is left out.

    Raises:
      ValueError: If a phase is unknown, or phases are requested without an adapter.
      TypeError: If the adapter lacks a requested phase, or a phase returns
        something other than a plain mapping (``ReadError`` is a ``TypeError``).

    """
    unknown = [phase for phase in phases if phase not in TRACKINIZER_PHASES]
    if unknown:
        raise ValueError("unsupported trackinizer phases: " + ", ".join(unknown))
    if not phases:
        return {}
    if adapter is None:
        raise ValueError(
            "trackinizer phases require a trackinizer adapter",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
        )
    if evidence_dir is not None:
        evidence_dir.mkdir(parents=True, exist_ok=True)
    evidence: dict[str, PlainRecord] = {}
    for phase in phases:
        operation: object = getattr(adapter, phase, None)
        if not callable(operation):
            raise TypeError(
                f"trackinizer adapter does not provide required phase {phase!r}",
            )
        if "evidence_dir" in inspect.signature(operation).parameters:
            result: object = operation(evidence_dir=evidence_dir)
        else:
            result = operation()
        if result is not None:
            evidence[phase] = from_plain(result, dict[str, PlainTree])
    return evidence


__all__ = ["TRACKINIZER_PHASES", "run_trackinizer_phases"]
