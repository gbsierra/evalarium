"""Sagent model settings passed through KnowOp."""

from __future__ import annotations

from configgle import Fig


class SagentSettings:
    """Sagent model configuration for campaign runs."""

    class Config(Fig["SagentSettings"]):
        model_provider: str | None = None
        """Model provider identifier used by Sagent (empty = use Sagent default)."""

        model: str | None = None
        """Model name used by Sagent (empty = use Sagent default)."""

        effort: str | None = None
        """Reasoning effort level passed to Sagent (empty = use Sagent default)."""

        extra_args: tuple[str, ...] = ()
        """Additional opaque CLI arguments forwarded to Sagent via KnowOp."""

    def __init__(self, config: Config) -> None:
        if config.model_provider is not None and not config.model_provider.strip():
            raise ValueError(
                "Sagent model_provider must not be empty when set",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.model is not None and not config.model.strip():
            raise ValueError(
                "Sagent model must not be empty when set",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.model_provider = config.model_provider
        self.model = config.model
        self.effort = config.effort
        self.extra_args = config.extra_args

    def as_cli_args(self) -> tuple[str, ...]:
        """Render non-empty Sagent settings as opaque CLI flags.

        Returns:
          args: ``--provider``, ``--model``, and ``--effort`` for each set value,
            then the extra arguments.

        """
        args: list[str] = []
        for flag, value in (
            ("--provider", self.model_provider),
            ("--model", self.model),
            ("--effort", self.effort),
        ):
            if value is not None and value != "":
                args.extend((flag, value))
        return (*args, *self.extra_args)

__all__ = ["SagentSettings"]

