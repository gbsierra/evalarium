"""Top-level runtime configuration shared by evaluation launchers."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field

import os

from configgle import Fig, Makeable

from evalarium.experimental.gabriel.shared.runtime.knowop import KnowOpRuntime
from evalarium.experimental.gabriel.shared.runtime.native import NativeRuntimeTarget
from evalarium.experimental.gabriel.shared.runtime.sagent import SagentSettings
from evalarium.experimental.gabriel.shared.runtime.trackinizer import TrackinizerTarget
from evalarium.lib.userdirs import base_dir_variables


class RuntimeBinding:
    """Operator-supplied runtime topology bound into an eval."""

    class Config(Fig["RuntimeBinding"]):
        knowop: Makeable[KnowOpRuntime] = field(default_factory=KnowOpRuntime.Config)
        """KnowOp placement and session settings."""

        sagent: Makeable[SagentSettings] = field(default_factory=SagentSettings.Config)
        """Default Sagent provider, model, and effort settings."""

        targets: MutableMapping[str, Makeable[TrackinizerTarget]] = field(
            default_factory=dict[str, Makeable[TrackinizerTarget]],
        )
        """Named Trackinizer targets keyed by logical target name."""

        native_runtimes: MutableMapping[str, Makeable[NativeRuntimeTarget]] = field(
            default_factory=dict[str, Makeable[NativeRuntimeTarget]],
        )
        """Pinned native repository checkouts keyed by owner."""

        require_native_runtimes: bool = False
        """Whether missing or mismatched native checkouts fail preflight."""

        values: MutableMapping[str, str] = field(default_factory=dict[str, str])
        """Dynamic values passed to execution and evaluation integrations.

        This is intentionally an escape hatch for integration-specific values.
        Stable runtime concepts should have typed fields above or in the owning
        integration rather than being silently added here.
        """

        launcher_environment: MutableMapping[str, str] = field(
            default_factory=dict[str, str],
        )
        """Explicit non-secret environment variables for the local launcher."""

        launcher_environment_inherit: tuple[str, ...] = (
            "PATH",
            "USER",
            "LANG",
            "LC_ALL",
        )
        """Shell variables the launcher inherits, beside the base directory ones."""

        launcher_environment_required: tuple[str, ...] = ("HOME", "PATH")
        """Shell environment variable names required for launch."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.knowop = config.knowop.make()
        self.sagent = config.sagent.make()
        self.targets = {name: cfg.make() for name, cfg in config.targets.items()}
        self.native_runtimes = {
            name: cfg.make() for name, cfg in config.native_runtimes.items()
        }
        self.require_native_runtimes = config.require_native_runtimes
        self.values = dict(config.values)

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
            for name in self.config.launcher_environment_inherit
            if name in os.environ
        }
        env.update(base_dir_variables())
        env.update(self.config.launcher_environment)
        missing = [
            name
            for name in self.config.launcher_environment_required
            if name not in env or not env[name]
        ]
        if missing:
            raise ValueError(
                "missing required launcher environment variables: "
                + ", ".join(missing),
            )
        return env

__all__ = ["RuntimeBinding"]

