"""Declared campaign input paths used by launch and hashing."""

from __future__ import annotations

from typing import TYPE_CHECKING

from treekle import json_loads


if TYPE_CHECKING:
    from pathlib import Path


def declared_input_paths(manifest: Path | None) -> tuple[Path, ...]:
    """Return the campaign input manifest and local files it declares.

    Args:
      manifest: ``Campaign.Config.input_manifest``, or ``None`` when unset.

    Returns:
      paths: The manifest, then each existing local ``acquisition`` file named
        by its ``inputs`` entries. Empty when the manifest is missing.

    """
    if manifest is None or not manifest.is_file():
        return ()
    paths = [manifest]
    try:
        document = json_loads(manifest.read_bytes())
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


__all__ = ["declared_input_paths"]
