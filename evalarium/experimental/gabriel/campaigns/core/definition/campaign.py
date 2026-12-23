"""Configgle campaign definition."""

from __future__ import annotations

from pathlib import Path

from configgle import Fig, Makeable

from evalarium.experimental.gabriel.campaigns.core.definition.workload import (
    CampaignWorkload,
)


class Campaign:
    """Reusable autonomous research campaign definition."""

    class Config(Fig["Campaign"]):
        name: str = ""
        """Unique campaign identifier."""

        description: str = ""
        """Short summary of the autonomous campaign procedure."""

        workload: Makeable[CampaignWorkload] | None = None
        """Default native workload used when an evaluation provides none."""

        prompt: Path | None = None
        """Path to the campaign's primary prompt markdown."""

        skills: tuple[Path, ...] = ()
        """Paths to campaign-owned SKILL.md operating instructions."""

        input_manifest: Path | None = None
        """Path to the campaign's immutable input manifest."""

    def __init__(self, config: Config) -> None:
        if not config.name.strip() or not config.description.strip():
            raise ValueError(
                "campaign name and description must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.config = config
        self.name = config.name
        self.description = config.description
        self.workload = config.workload.make() if config.workload is not None else None
        self.prompt = config.prompt
        self.skills = tuple(config.skills)
        self.input_manifest = config.input_manifest

__all__ = ["Campaign"]
