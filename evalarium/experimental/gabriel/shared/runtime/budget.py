"""Execution budgets for one evaluation run."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self, TypedDict, cast, override

import re

from configgle import Fig
from treekle import from_plain


if TYPE_CHECKING:
    from collections.abc import Mapping


def normalize_duration(value: float | str | None, name: str) -> float | None:
    """Parse a duration into seconds.

    Args:
      value: Seconds; ``M:S`` or ``H:M:S``; or an amount with an ``s``, ``m``,
        or ``h`` unit (``8m``, ``1.5h``).
      name: The setting's name, for errors.

    Returns:
      seconds: The duration, or ``None`` when ``value`` is.

    Raises:
      TypeError: If ``value`` is a bool.
      ValueError: If ``value`` is malformed or negative.

    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise TypeError(f"{name} must be a number")
    if isinstance(value, str) and ":" in value:
        parts = [float(part) for part in value.split(":")]
        if len(parts) not in {2, 3}:
            raise ValueError(f"{name} must be seconds, H:M:S, or a unit duration")
        result = cast(
            float,
            sum(part * 60**power for power, part in enumerate(reversed(parts))),
        )
    elif isinstance(value, str) and (
        match := re.fullmatch(
            r"(?P<amount>\d+(?:\.\d+)?)\s*(?P<unit>[smh])",
            value.strip().lower(),
        )
    ):
        result = float(match["amount"]) * {"s": 1, "m": 60, "h": 3600}[match["unit"]]
    else:
        result = float(value)
    if result < 0:
        raise ValueError(f"{name} must not be negative")
    return result


class _ResourceBudget(TypedDict, total=False):
    """The ``resource_budget`` section of an eval's controls."""

    max_duration_seconds: float | str | None
    max_cost_usd: float | None

class ExecutionBudget:
    """Normalized execution bounds for one eval run."""

    class Config(Fig["ExecutionBudget"]):
        max_duration_seconds: float | str | None = None
        """Maximum wall-clock duration in seconds (also accepts '8m', '1:30')."""

        max_cost_usd: float | None = None
        """Maximum monetary spend in USD; None means unbounded."""

        @override
        def finalize(self) -> Self:
            if isinstance(self.max_duration_seconds, str):
                self.max_duration_seconds = normalize_duration(
                    self.max_duration_seconds,
                    "max_duration_seconds",
                )
            return super().finalize()

    def __init__(self, config: Config) -> None:
        if config.max_cost_usd is not None and config.max_cost_usd < 0:
            raise ValueError(
                "max_cost_usd must not be negative",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.max_duration_seconds = normalize_duration(
            config.max_duration_seconds,
            "max_duration_seconds",
        )
        self.max_cost_usd = config.max_cost_usd

    @classmethod
    def from_controls(
        cls,
        controls: Mapping[str, object],
        *,
        budget_usd: float | None = None,
    ) -> ExecutionBudget:
        """Build a budget from an eval's controls mapping.

        Args:
          controls: The controls; their ``resource_budget`` sets the bounds.
          budget_usd: A spend cap; the lower of it and the controls' cap wins.

        Returns:
          budget: The bounds.

        Raises:
          ValueError: If ``budget_usd`` is negative.

        """
        raw = from_plain(
            controls.get("resource_budget"),
            _ResourceBudget,
            default=_ResourceBudget(),
        )
        cost = raw.get("max_cost_usd")
        if budget_usd is not None:
            if budget_usd < 0:
                raise ValueError(
                    "eval budget_usd must not be negative",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
                )
            cost = budget_usd if cost is None else min(cost, budget_usd)
        config = cls.Config()
        config.max_duration_seconds = normalize_duration(
            raw.get("max_duration_seconds"),
            "max_duration_seconds",
        )
        config.max_cost_usd = cost
        return config.make()

    def bounded_duration(self, requested: float | str | None) -> float | None:
        """Return a requested duration, checked against this budget.

        Args:
          requested: The duration asked for, in any form ``normalize_duration``
            reads; ``None`` asks for the budget's own bound.

        Returns:
          seconds: The requested duration, or the budget's bound.

        Raises:
          ValueError: If the request exceeds the budget.

        """
        value = normalize_duration(requested, "time_limit")
        if value is None:
            return self.max_duration_seconds
        if self.max_duration_seconds is not None and value > self.max_duration_seconds:
            raise ValueError(
                "requested execution time exceeds eval max_duration_seconds: "  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
                f"{value} > {self.max_duration_seconds}",
            )
        return value

__all__ = ["ExecutionBudget", "normalize_duration"]

