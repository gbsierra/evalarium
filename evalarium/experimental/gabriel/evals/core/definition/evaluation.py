"""Configgle definitions for controlled evaluations.

This module describes an evaluation protocol.  It does not execute campaigns,
benchmarks, or collectors; those behaviors live under ``core.execution``.
"""

from __future__ import annotations

from collections.abc import MutableMapping, MutableSequence
from dataclasses import field
from pathlib import Path

from configgle import Fig, Makeable
from treekle import PlainTree

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
)
from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.evals.core.definition.integrations import (
    IntegrationBinding,
)
from evalarium.experimental.gabriel.evals.core.execution.contracts import (  # noqa: TC001 -- Configgle overrides resolve these annotations at runtime.
    CollectorProtocol,
    ExecutorProtocol,
)
from evalarium.experimental.gabriel.shared.prompts import Prompt
from evalarium.experimental.gabriel.shared.runtime import EvaluationRuntime


class Evaluation:
    """The declarative Configgle definition of one controlled evaluation."""

    class Config(Fig["Evaluation"]):
        name: str = ""
        objective: str = ""

        campaigns: MutableMapping[str, Makeable[Campaign]] = field(
            default_factory=dict[str, Makeable[Campaign]],
        )
        benchmarks: MutableMapping[str, Makeable[Benchmark]] = field(
            default_factory=dict[str, Makeable[Benchmark]],
        )

        runtime: Makeable[EvaluationRuntime] = field(
            default_factory=EvaluationRuntime.Config
        )

        # Sagent backend, or a benchmark runner when the evaluation is
        # benchmark-only. Execution supplies the benchmark runner when unset.
        executor: Makeable["ExecutorProtocol"] | None = None
        collector: Makeable["CollectorProtocol"] | None = None

        prompt: Makeable[Prompt] | None = None
        inputs: tuple[Path, ...] = ()
        """Eval-owned provenance files hashed into the run receipt."""
        candidate: MutableMapping[str, PlainTree] = field(
            default_factory=dict[str, PlainTree],
        )
        """Opaque candidate context passed to native benchmark executors."""
        integrations: MutableSequence[Makeable[IntegrationBinding]] = field(
            default_factory=list[Makeable[IntegrationBinding]],
        )
        """Native integrations enabled by this evaluation."""


__all__ = ["Evaluation"]
