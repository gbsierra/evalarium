"""Typed native workload bindings.

Campaigns and evaluations may select a native workload. A workload binding
describes the domain-native evaluator or experiment that the Sagent swarm may
invoke. The binding is data; Evalarium does not execute the workload itself.
"""

from __future__ import annotations

from configgle import Fig


class CampaignWorkload:
    """Reference to a native workload selected for a campaign invocation."""

    class Config(Fig["CampaignWorkload"]):
        owner: str = ""
        """Repository or component owning the workload."""

        factory: str = ""
        """Dotted factory/runner reference understood by the owning tool."""

        overrides: tuple[str, ...] = ()
        """Domain-native typed overrides passed through by the swarm."""

        result_path: str = ""
        """Expected result artifact path or result contract key."""

        primary_metric: str = ""
        """Metric emitted by this workload, when it has a primary metric."""

    def __init__(self, config: Config) -> None:
        if bool(config.owner.strip()) != bool(config.factory.strip()):
            raise ValueError("workload owner and factory must be set together")
        self.config = config
        self.owner = config.owner
        self.factory = config.factory
        self.overrides = tuple(config.overrides)
        self.result_path = config.result_path
        self.primary_metric = config.primary_metric

    def as_context(self) -> dict[str, object]:
        """Return plain data suitable for prompts, plans, and receipts.

        Returns:
          context: Plain workload fields for prompts, plans, and receipts.

        """
        return {
            "owner": self.owner,
            "factory": self.factory,
            "overrides": list(self.overrides),
            "result_path": self.result_path,
            "primary_metric": self.primary_metric,
        }


__all__ = ["CampaignWorkload"]
