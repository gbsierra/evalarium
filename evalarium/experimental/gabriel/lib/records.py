"""Small JSON-shaped data contracts shared across Gabriel's core packages."""

from __future__ import annotations

from collections.abc import Mapping

from treekle import PlainTree


type PlainRecord = Mapping[str, PlainTree]
"""A mapping whose values can cross a Treekle plain-data boundary."""


__all__ = ["PlainRecord"]
