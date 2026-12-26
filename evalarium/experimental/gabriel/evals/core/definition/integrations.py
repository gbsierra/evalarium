"""Native integration contracts used by complete evaluation configs."""

from __future__ import annotations

from collections.abc import Callable, Mapping, MutableMapping
from dataclasses import field

from configgle import Fig
from treekle import PlainTree

from evalarium.experimental.gabriel.evals.core.execution.prepared_run import PreparedRun


class IntegrationBinding:
    """Optional native integration attached to one evaluation config."""

    class Config(Fig["IntegrationBinding"]):
        name: str = ""
        """Integration identifier, such as ``trackinizer.systemone``."""

        factory: Callable[[], object] | None = None
        """Optional native integration factory owned by the evaluation."""

        settings: MutableMapping[str, PlainTree] = field(
            default_factory=dict[str, PlainTree],
        )
        """Integration configuration mapping."""

        secret_names: tuple[str, ...] = ()
        """Names of environment secrets required by this integration."""

        session_env_builder: Callable[[PreparedRun], Mapping[str, str]] | None = None
        """Optional callable returning session environment variables."""

        preflight_check: Callable[[PreparedRun], None] | None = None
        """Optional callable validating integration invariants before execution."""

    def __init__(self, config: Config) -> None:
        if not config.name.strip():
            raise ValueError(
                "integration name must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.name = config.name
        self.factory = config.factory
        self.settings = dict(config.settings)
        self.secret_names = config.secret_names
        self.session_env_builder = config.session_env_builder
        self.preflight_check = config.preflight_check


__all__ = ["IntegrationBinding"]
