"""Configgle definitions for reusable prompts and prompt blocks."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field
from pathlib import Path

from configgle import Fig, Makeable


class Prompt:
    """One ordered prompt made from named, reusable blocks.

    ``Prompt`` is the generic prompt value used by campaigns and evaluations.
    Blocks render in mapping insertion order. The prompt does not assign
    meaning to a block name or provide concrete research instructions.
    """

    class Config(Fig["Prompt"]):
        blocks: MutableMapping[str, Makeable[PromptBlock]] = field(
            default_factory=dict,
        )
        """Named prompt blocks; the names are owned by the caller."""

    def __init__(self, config: Config) -> None:
        self.blocks = tuple(block.make() for block in config.blocks.values())


class PromptBlock:
    """One markdown source inside a prompt."""

    class Config(Fig["PromptBlock"]):
        path: Path | None = None
        """Path to the markdown source file for this prompt block."""

        separator_before: str = "\n\n"
        """Separator inserted before this block when rendering."""

    def __init__(self, config: Config) -> None:
        if config.path is None:
            raise ValueError(
                "prompt block path must be set",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.path = config.path
        self.separator_before = config.separator_before


__all__ = ["Prompt", "PromptBlock"]
