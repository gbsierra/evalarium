"""Configgle definitions for controlled evaluations.

This module describes an evaluation protocol.  It does not execute campaigns,
benchmarks, or collectors; those behaviors live under ``core.execution``.
"""

from __future__ import annotations

from collections.abc import MutableMapping, MutableSequence
from dataclasses import field
from pathlib import Path

import hashlib
import json

from configgle import Fig, Makeable
from treekle import PlainTree, from_plain, to_plain

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
)
from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.campaigns.core.definition.prompts import Prompt
from evalarium.experimental.gabriel.evals.core.definition.integrations import (
    IntegrationBinding,
)
from evalarium.experimental.gabriel.evals.core.execution.contracts import (  # noqa: TC001 -- Configgle overrides resolve these annotations at runtime.
    CollectorProtocol,
    ExecutorProtocol,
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
        # Execution.
        runtime: Makeable[RuntimeBinding] = field(default_factory=RuntimeBinding.Config)
        budget: Makeable[ExecutionBudget] = field(
            default_factory=ExecutionBudget.Config,
        )
        # These are declarative injection points.  Execution supplies defaults
        # when they are left unset; implementations do not belong here.
        executor: Makeable["ExecutorProtocol"] | None = None
        collector: Makeable["CollectorProtocol"] | None = None

        # Evaluation-level resources.
        prompt: Makeable[Prompt] | None = None
        inputs: tuple[Path, ...] = ()
        """Eval-owned provenance files hashed into the run receipt."""
        target_name: str | None = None
        """Optional runtime target selected by this complete evaluation."""
        candidate: MutableMapping[str, PlainTree] = field(
            default_factory=dict[str, PlainTree],
        )
        """Opaque candidate context passed to native benchmark executors."""
        integrations: MutableSequence[Makeable[IntegrationBinding]] = field(
            default_factory=list[Makeable[IntegrationBinding]],
        )
        """Native integrations enabled by this evaluation."""


def config_digest(config: Evaluation.Config) -> str:
    """Return the deterministic digest of an evaluation definition."""
    encoded = json.dumps(
        from_plain(to_plain(config), dict[str, PlainTree]),
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(encoded.encode()).hexdigest()


__all__ = ["Evaluation", "config_digest"]
