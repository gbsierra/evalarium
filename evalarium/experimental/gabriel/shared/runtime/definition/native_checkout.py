"""Pinned native repository checkouts used for preflight validation."""

from __future__ import annotations

from typing import TYPE_CHECKING

from configgle import Fig


if TYPE_CHECKING:
    from pathlib import Path


class NativeCheckout:
    """One pinned native repository checkout used by a campaign or eval."""

    class Config(Fig["NativeCheckout"]):
        owner: str = ""
        """Owning Rekursiv repository name (e.g. 'priml', 'sagent')."""
        revision: str = ""
        """Pinned git commit SHA or revision string."""
        capabilities: tuple[str, ...] = ()
        """Declared native capability tags."""

    def __init__(self, config: Config) -> None:
        if not config.owner.strip() or not config.revision.strip():
            raise ValueError(
                "native runtime owner and revision must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.config = config
        self.owner = config.owner
        self.revision = config.revision
        self.capabilities = config.capabilities
        self.repository: Path | None = None
        self.python: Path | None = None
        self.executable: Path | None = None
        self.source_paths: tuple[Path, ...] = ()
        self.imports: tuple[str, ...] = ()
        self.allow_dirty = False
        self.approved_dirty_patch_sha256 = ""
        self.allowed_untracked_prefixes: tuple[str, ...] = ()


__all__ = ["NativeCheckout"]
