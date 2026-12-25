"""Evaluation launch settings shared by evaluation launchers."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field

import os

from configgle import Fig, Makeable

from evalarium.experimental.gabriel.shared.runtime.definition.execution_budget import (
    ExecutionBudget,
)
from evalarium.experimental.gabriel.shared.runtime.definition.knowop_session import (
    KnowOpSession,
)
from evalarium.experimental.gabriel.shared.runtime.definition.native_checkout import (
    NativeCheckout,
)
from evalarium.experimental.gabriel.shared.runtime.definition.sagent_model import (
    SagentModel,
)
from evalarium.experimental.gabriel.shared.runtime.definition.trackinizer_graph import (
    TrackinizerGraph,
)
from evalarium.experimental.gabriel.shared.runtime.definition.trackinizer_lifecycle import (
    TrackinizerLifecycle,
)
from evalarium.lib.userdirs import base_dir_variables


class EvaluationRuntime:
    """Launch settings bound into one evaluation."""

    class Config(Fig["EvaluationRuntime"]):
        knowop: Makeable[KnowOpSession] = field(default_factory=KnowOpSession.Config)
        """KnowOp placement and session settings."""
        sagent: Makeable[SagentModel] = field(default_factory=SagentModel.Config)
        """Default Sagent provider, model, and effort settings."""

        native_runtimes: MutableMapping[str, Makeable[NativeCheckout]] = field(
            default_factory=dict[str, Makeable[NativeCheckout]],
        )
        """Pinned native repository checkouts keyed by owner."""

        budget: Makeable[ExecutionBudget] = field(
            default_factory=ExecutionBudget.Config,
        )
        """Session duration, launcher wait, and Sagent spend cap."""
        target: Makeable[TrackinizerGraph] | None = None
        """Optional Trackinizer destination owned by this complete evaluation."""
        trackinizer: Makeable[TrackinizerLifecycle] = field(
            default_factory=TrackinizerLifecycle.Config,
        )
        """Trackinizer lifecycle and local deployment settings."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.knowop = config.knowop.make()
        self.sagent = config.sagent.make()
        self.native_runtimes = {
            name: cfg.make() for name, cfg in config.native_runtimes.items()
        }
        self.budget = config.budget.make()
        self.target = config.target.make() if config.target is not None else None
        self.trackinizer = config.trackinizer.make()
        self.require_native_runtimes = False
        self.launcher_environment: dict[str, str] = {}
        self.launcher_environment_inherit = ("PATH", "USER", "LANG", "LC_ALL")
        self.launcher_environment_required = ("HOME", "PATH")

    def local_launcher_environment(self) -> dict[str, str]:
        """Build the explicit environment passed to local launcher processes.

        Returns:
          environment: The inherited and base directory variables as set now,
            overlaid with the explicit launcher variables.

        Raises:
          ValueError: If a required variable is missing or empty.

        """
        env = {
            name: os.environ[name]
            for name in self.launcher_environment_inherit
            if name in os.environ
        }
        env.update(base_dir_variables())
        env.update(self.launcher_environment)
        missing = [
            name
            for name in self.launcher_environment_required
            if name not in env or not env[name]
        ]
        if missing:
            raise ValueError(
                "missing required launcher environment variables: "
                + ", ".join(missing),
            )
        return env


__all__ = ["EvaluationRuntime"]
