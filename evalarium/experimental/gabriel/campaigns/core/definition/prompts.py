"""Configgle prompt-block and prompt-profile definitions."""

from __future__ import annotations

from collections.abc import MutableSequence
from dataclasses import field
from pathlib import Path

from configgle import Fig, Makeable


class PromptBlock:
    """One ordered block inside a versioned prompt profile."""

    class Config(Fig["PromptBlock"]):
        id: str = ""
        """Stable block identifier within the profile."""

        kind: str = "extension"
        """Block kind: policy, topology, role, integration, or extension."""

        path: Path | None = None
        """Path to the markdown source file for this prompt block."""

        owner: str | None = None
        """Optional owning component/repository name."""

        separator_before: str = "\n\n"
        """Separator inserted before this block when rendering."""

    def __init__(self, config: Config) -> None:
        if not config.id.strip():
            raise ValueError(
                "prompt block id must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.kind not in {
            "policy",
            "topology",
            "role",
            "integration",
            "extension",
        }:
            raise ValueError(f"unsupported prompt block kind: {config.kind!r}")
        if config.path is None:
            raise ValueError(
                "prompt block path must be set",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.id = config.id
        self.kind = config.kind
        self.path = config.path
        self.owner = config.owner
        self.separator_before = config.separator_before


class PromptProfile:
    """Composable prompt profile replacing YAML block lists."""

    class Config(Fig["PromptProfile"]):
        name: str = ""
        """Logical profile identifier."""

        topology: Makeable[PromptBlock] | None = None
        """Named topology block, if this profile declares one."""

        coordination: Makeable[PromptBlock] | None = None
        """Named coordination-policy block, if declared."""

        deadline: Makeable[PromptBlock] | None = None
        """Named deadline-policy block, if declared."""

        blocks: MutableSequence[Makeable[PromptBlock]] = field(
            default_factory=list[Makeable[PromptBlock]],
        )
        """Ordered prompt blocks composed into the rendered prompt."""

    def __init__(self, config: Config) -> None:
        self.name = config.name
        named = tuple(
            block.make()
            for block in (config.topology, config.coordination, config.deadline)
            if block is not None
        )
        self.blocks = named + tuple(block.make() for block in config.blocks)

    @property
    def sources(self) -> tuple[Path, ...]:
        """Return the ordered prompt source file paths."""
        return tuple(block.path for block in self.blocks)


__all__ = ["PromptBlock", "PromptProfile"]
