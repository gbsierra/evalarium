"""The ExecutionPlan handoff contract and the integration hooks that read it."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from treekle import PlainTree

from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.shared.runtime import (
    NativeRuntimeTarget,
    TrackinizerTarget,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ExecutionPlan:
    """Prepared handoff passed from Evaluation to executors and integrations.

    Built once per run so that rendered prompt bytes, SHA-256 provenance,
    resolved target, timeout bounds, and environments never diverge between
    ``Evaluation.run()`` and the executor that invokes the native CLI.
    """

    campaigns: Mapping[str, Campaign]
    run_id: str
    output_dir: Path
    rendered_prompt: str
    prompt_sources: tuple[str, ...]
    prompt_sha256: str | None
    skill_sources: tuple[str, ...]
    skill_digests: Mapping[str, str]
    launcher_env: Mapping[str, str]
    session_env: Mapping[str, str]
    timeout_seconds: float | None
    native_revisions: Mapping[str, str]
    native_runtimes: Mapping[str, NativeRuntimeTarget] = field(
        default_factory=dict[str, NativeRuntimeTarget],
    )
    runtime_values: Mapping[str, str] = field(default_factory=dict[str, str])
    selected_target: TrackinizerTarget | None
    input_digests: Mapping[str, str] = field(default_factory=dict[str, str])
    treatment_overrides: tuple[str, ...] = ()
    treatment_factors: Mapping[str, PlainTree] = field(
        default_factory=dict[str, PlainTree],
    )
    treatment_integrations: Mapping[str, Mapping[str, PlainTree]] = field(
        default_factory=dict[str, Mapping[str, PlainTree]],
    )
    base_config_sha256: str | None = None
    resolved_config_sha256: str | None = None

    @property
    def primary_campaign(self) -> Campaign | None:
        """Return the first campaign for a native single-session launcher."""
        return next(iter(self.campaigns.values()), None)


class SessionEnvBuilder(Protocol):
    """Returns the session variables an integration adds for a run."""

    def __call__(self, plan: ExecutionPlan, /) -> Mapping[str, str]:
        """Return the variables to add.

        Args:
          plan: The run's plan.

        Returns:
          environment: Each variable's value, by name.

        """
        ...


class PreflightCheck(Protocol):
    """Checks an integration's invariants before a run."""

    def __call__(self, plan: ExecutionPlan, /) -> None:
        """Raise when the run must not start.

        Args:
          plan: The run's plan.

        """
        ...


__all__ = ["ExecutionPlan", "PreflightCheck", "SessionEnvBuilder"]
