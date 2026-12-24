"""Configgle campaign definition."""

from __future__ import annotations

from pathlib import Path

import json

from configgle import Fig, Makeable

from evalarium.experimental.gabriel.campaigns.core.definition.prompts import Prompt


class Campaign:
    """Reusable autonomous research campaign definition."""

    class Config(Fig["Campaign"]):
        name: str = ""
        """Unique campaign identifier."""

        description: str = ""
        """Short summary of the autonomous campaign procedure."""

        prompt: Makeable[Prompt] | None = None
        """The campaign's ordered prompt blocks."""

        skills: tuple[Path, ...] = ()
        """Paths to campaign-owned SKILL.md operating instructions."""

        input_manifest: Path | None = None
        """Path to the campaign-wide input contract shared by its runs."""

    def __init__(self, config: Config) -> None:
        if not config.name.strip() or not config.description.strip():
            raise ValueError(
                "campaign name and description must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.config = config
        self.name = config.name
        self.description = config.description
        self.prompt = config.prompt.make() if config.prompt is not None else None
        self.skills = tuple(config.skills)
        self.input_manifest = config.input_manifest

    def declared_input_paths(self) -> tuple[Path, ...]:
        """Return the manifest and local files it declares.

        The manifest itself is always included. Entries may additionally
        point to local acquisition documents through ``acquisition``. This
        method only discovers local provenance files; it does not claim that
        an operator-owned or native resource has been fetched.
        """
        manifest = self.input_manifest
        if manifest is None or not manifest.is_file():
            return ()
        paths = [manifest]
        try:
            document = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return (manifest,)
        inputs = document.get("inputs", []) if isinstance(document, dict) else []
        if isinstance(inputs, dict):
            entries = inputs.values()
        elif isinstance(inputs, list):
            entries = inputs
        else:
            return (manifest,)
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            acquisition = entry.get("acquisition")
            if not isinstance(acquisition, str):
                continue
            candidate = (manifest.parent / acquisition).resolve()
            if candidate.is_file():
                paths.append(candidate)
        return tuple(dict.fromkeys(paths))

__all__ = ["Campaign"]
