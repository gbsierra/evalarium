"""Configgle definitions for controlled evaluations.

This module describes an evaluation protocol.  It does not execute campaigns,
benchmarks, or collectors; those behaviors live under ``core.execution``.
"""

from __future__ import annotations

from collections.abc import MutableMapping, MutableSequence
from dataclasses import field
from pathlib import Path
from typing import Self, override

import hashlib
import json

from configgle import Fig, Makeable
from treekle import PlainTree, from_plain, to_plain

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
)
from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.campaigns.core.definition.prompts import Prompt
from evalarium.experimental.gabriel.evals.core.definition.treatments import (
    TreatmentSpec,
)
from evalarium.experimental.gabriel.shared.runtime import (
    ExecutionBudget,
    RuntimeBinding,
)


class Evaluation:
    """The declarative Configgle definition of one controlled evaluation."""

    class Config(Fig["Evaluation"]):
        # Identity and research subjects.
        name: str = ""
        objective: str = ""
        campaigns: MutableMapping[str, Makeable[Campaign]] = field(
            default_factory=dict[str, Makeable[Campaign]],
        )
        benchmarks: MutableMapping[str, Makeable[Benchmark]] = field(
            default_factory=dict[str, Makeable[Benchmark]],
        )
        # A/B protocol.
        treatments: MutableSequence[Makeable[TreatmentSpec]] = field(
            default_factory=list[Makeable[TreatmentSpec]],
        )
        repetitions: int = 1

        # Execution.
        runtime: Makeable[RuntimeBinding] = field(default_factory=RuntimeBinding.Config)
        budget: Makeable[ExecutionBudget] = field(
            default_factory=ExecutionBudget.Config,
        )
        # These are declarative injection points.  Execution supplies defaults
        # when they are left unset; implementations do not belong here.
        executor: Makeable[object] | None = None
        collector: Makeable[object] | None = None
        lifecycle: Makeable[object] | None = None
        lifecycle_phases: tuple[str, ...] = ()

        # Evaluation-level resources.
        prompt: Makeable[Prompt] | None = None
        skills: tuple[Path, ...] = ()
        inputs: tuple[Path, ...] = ()

        # Run output and internal reproducibility state.
        output_dir: Path | None = None

        @override
        def finalize(self) -> Self:
            return super().finalize()


def config_digest(config: Evaluation.Config) -> str:
    """Return the deterministic digest of an evaluation definition."""
    encoded = json.dumps(
        from_plain(to_plain(config), dict[str, PlainTree]),
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(encoded.encode()).hexdigest()


__all__ = ["Evaluation", "config_digest"]
