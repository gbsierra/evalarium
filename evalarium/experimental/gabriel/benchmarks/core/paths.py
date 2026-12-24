"""Paths for operator-local benchmark input data."""

from __future__ import annotations

from pathlib import Path

import os

from evalarium.lib.userdirs import cache_dir


def resolve_data_root(*parts: str) -> Path:
    """Return an operator-local benchmark data directory.

    ``REKURSIV_DATA_DIR`` selects the shared root when it is set. Otherwise,
    benchmark data lives below the user's cache directory. This function only
    computes a path; it does not create directories or acquire data.

    Args:
      *parts: Path segments below the operator-local data root.

    Returns:
      path: The resolved data directory.

    """
    base = os.environ.get("REKURSIV_DATA_DIR", "")
    root = (
        Path(base).expanduser() if base else cache_dir() / "rekursiv-ai" / "evalarium"
    )
    return root.joinpath(*parts).resolve()


__all__ = ["resolve_data_root"]
