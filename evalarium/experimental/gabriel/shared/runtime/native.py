"""Pinned native repository targets used for preflight validation."""

from __future__ import annotations

from pathlib import Path

import re

from configgle import Fig


class NativeRuntimeTarget:
    """One pinned native repository checkout used by a campaign or eval."""

    class Config(Fig["NativeRuntimeTarget"]):
        owner: str = ""
        """Owning Rekursiv repository name (e.g. 'priml', 'sagent')."""

        repository: Path | None = None
        """Absolute path to the native repository checkout."""

        revision: str = ""
        """Pinned git commit SHA or revision string."""

        python: Path | None = None
        """Optional Python interpreter path for this native runtime."""

        executable: Path | None = None
        """Optional CLI executable path for this native runtime."""

        source_paths: tuple[Path, ...] = ()
        """Source directories verified against the pinned revision."""

        imports: tuple[str, ...] = ()
        """Module import paths required during preflight."""

        capabilities: tuple[str, ...] = ()
        """Declared native capability tags."""

        source_branch: str | None = None
        """Optional expected git branch name."""

        allow_dirty: bool = False
        """Whether uncommitted tracked changes are allowed."""

        approved_dirty_patch_sha256: str = ""
        """Optional SHA-256 digest of an approved dirty patch."""

        allowed_untracked_prefixes: tuple[str, ...] = ()
        """Untracked path prefixes permitted during preflight."""

    def __init__(self, config: Config) -> None:
        if not config.owner.strip() or not config.revision.strip():
            raise ValueError(
                "native runtime owner and revision must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        repository = config.repository
        if repository is None or not repository.is_absolute():
            raise ValueError(
                "native runtime repository must be an absolute path",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.python is None and config.executable is None:
            raise ValueError(
                "native runtime needs a python or executable entrypoint",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.approved_dirty_patch_sha256:
            if not re.fullmatch(r"[0-9a-fA-F]{64}", config.approved_dirty_patch_sha256):
                raise ValueError(
                    "approved_dirty_patch_sha256 must be a SHA-256 hex digest",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
                )
            if not config.allow_dirty:
                raise ValueError(
                    "approved_dirty_patch_sha256 requires allow_dirty=True",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
                )
        self.config = config
        self.owner = config.owner
        self.repository = repository
        self.revision = config.revision
        self.python = config.python
        self.executable = config.executable
        self.source_paths = config.source_paths
        self.imports = config.imports
        self.capabilities = config.capabilities
        self.source_branch = config.source_branch
        self.allow_dirty = config.allow_dirty
        self.approved_dirty_patch_sha256 = config.approved_dirty_patch_sha256
        self.allowed_untracked_prefixes = config.allowed_untracked_prefixes

__all__ = ["NativeRuntimeTarget"]

