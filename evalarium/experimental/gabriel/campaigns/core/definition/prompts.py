"""Configgle definitions for reusable prompt blocks and prompts."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field
from pathlib import Path

from configgle import Fig, Makeable


class PromptBlock:
    """One ordered, reusable block inside a prompt."""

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


class Prompt:
    """One ordered prompt made from named, reusable blocks.

    ``Prompt`` is the generic prompt value used by campaigns and evaluations.
    It knows how to order and render prompt sources, but it does not assign
    meaning to a block name or provide concrete research instructions.
    """

    class Config(Fig["Prompt"]):
        name: str = ""
        """Logical prompt identifier."""

        blocks: MutableMapping[str, Makeable[PromptBlock]] = field(
            default_factory=dict[str, Makeable[PromptBlock]],
        )
        """Named prompt blocks; the names are owned by the caller."""

        order: tuple[str, ...] = ()
        """Block names in render order; empty means mapping insertion order."""

    def __init__(self, config: Config) -> None:
        names = tuple(config.blocks)
        order = config.order or names
        if len(order) != len(set(order)):
            raise ValueError("prompt block order must not contain duplicates")
        unknown = tuple(name for name in order if name not in config.blocks)
        if unknown:
            raise ValueError(
                "prompt block order names are not declared: "
                + ", ".join(unknown),
            )
        self.name = config.name
        self.blocks = tuple(config.blocks[name].make() for name in order)

    @property
    def sources(self) -> tuple[Path, ...]:
        """Return the ordered source paths used by this prompt."""
        return tuple(block.path for block in self.blocks)

    def render(self) -> tuple[str, tuple[Path, ...]]:
        """Read existing block files and return text plus contributing sources.

        Missing files are skipped so callers can use the same behavior during
        configuration inspection and execution. Validation of required files
        remains the responsibility of the owning campaign or evaluation.
        """
        chunks: list[str] = []
        sources: list[Path] = []
        for block in self.blocks:
            if not block.path.is_file():
                continue
            text = block.path.read_bytes().decode()
            separator = block.separator_before if chunks else ""
            chunks.append(separator + text)
            sources.append(block.path)
        return "".join(chunks), tuple(sources)


__all__ = ["Prompt", "PromptBlock"]
