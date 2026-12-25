"""Load operator-local launch settings without changing portable campaigns."""

from __future__ import annotations

from collections.abc import MutableMapping  # noqa: TC003 -- Treekle resolves the runtime annotation.
from dataclasses import field
from typing import TYPE_CHECKING

from configgle import Dataclass
from treekle import from_plain, json_loads


if TYPE_CHECKING:
    from pathlib import Path


class LocalRuntimeTarget(Dataclass):
    """One operator-selected checkout or interpreter.

    This is the small, local counterpart of the richer runtime target owned by
    an evaluation. It contains paths chosen on the current machine; revisions,
    capabilities, and launch policy remain in the typed evaluation runtime.
    """

    repository: str = ""
    """Local repository or worktree path."""

    python: str = ""
    """Python interpreter used with the local checkout."""

    executable: str = ""
    """Optional executable path for a native launcher."""

    revision: str = ""
    """Optional expected revision, when the operator pins one locally."""

    home: str = ""
    """Optional Trackinizer home whose config directory holds trax profiles."""

    service_key_dir: str = ""
    """Optional directory holding Trackinizer service keys."""

    url: str = ""
    """Optional Trackinizer endpoint when this evaluation attaches to a server."""


class LocalKnowOpTarget(LocalRuntimeTarget):
    """Local KnowOp checkout plus the approved host selection."""

    host: str = ""
    """Operator-approved KnowOp host identifier."""


class LocalRuntimeData(Dataclass):
    """Machine-specific settings needed to launch a real campaign.

    Campaign definitions are portable and committed. This object keeps local
    repository paths, Python interpreters, host choices, and scratch storage
    outside those definitions. Operators can therefore run the same campaign
    on different machines without committing their local environment.
    """

    scratch_dir: str = ""
    """Base directory for generated run artifacts and databases."""

    knowop: LocalKnowOpTarget = field(default_factory=LocalKnowOpTarget)
    """Local KnowOp checkout, interpreter, executable, and host."""

    sagent: LocalRuntimeTarget = field(default_factory=LocalRuntimeTarget)
    """Local Sagent checkout and interpreter."""

    priml: LocalRuntimeTarget = field(default_factory=LocalRuntimeTarget)
    """Local PriML checkout and interpreter."""

    trackinizer: MutableMapping[str, LocalRuntimeTarget] = field(
        default_factory=dict[str, LocalRuntimeTarget],
    )
    """Named local Trackinizer checkouts, keyed by evaluation target."""

    values: MutableMapping[str, str] = field(default_factory=dict[str, str])
    """Additional local scalar bindings (keys preserved on load)."""


def load_local_runtime(path: Path) -> LocalRuntimeData:
    """Load operator settings used to launch a campaign on one machine.

    The file is normally gitignored so local paths and host choices do not
    become part of the portable campaign definition.

    A known key matches its field in any case; every other key keeps its case
    in ``values``. Values are read as text, and a null one is left out.

    Args:
      path: The JSON file.

    Returns:
      data: The local runtime bindings.

    Raises:
      TypeError: If the file's root is not a mapping.

    """
    resolved = path.expanduser().resolve()
    raw = json_loads(resolved.read_bytes())
    if not isinstance(raw, dict):
        raise TypeError(f"local runtime config must be a mapping: {resolved}")
    normalized = _normalize_local_runtime(raw)
    return from_plain(normalized, LocalRuntimeData, allow_imports=False)


def _normalize_local_runtime(raw: dict[object, object]) -> dict[str, object]:
    """Normalize grouped settings and the legacy flat manifest into one tree."""
    normalized: dict[str, object] = {}
    values: dict[str, str] = {}

    for raw_key, raw_value in raw.items():
        if not isinstance(raw_key, str) or raw_value is None:
            continue
        key = raw_key.lower()
        if key == "values":
            if isinstance(raw_value, dict):
                values.update(
                    {
                        str(name): str(value)
                        for name, value in raw_value.items()
                        if value is not None
                    },
                )
            else:
                values[raw_key] = str(raw_value)
            continue
        if key in {"scratch_dir", "knowop", "sagent", "priml", "trackinizer"}:
            normalized[key] = raw_value
            continue

        # Preserve the original flat format while the manifest migrates to
        # grouped entries. These aliases are intentionally narrow so a typo
        # still remains visible in ``values``.
        if key in {
            "knowop_repo",
            "knowop_python",
            "knowop_executable",
            "knowop_revision",
            "knowop_host",
            "sagent_repo",
            "sagent_python",
            "sagent_executable",
            "sagent_revision",
            "priml_repo",
            "priml_python",
            "priml_executable",
            "priml_revision",
        }:
            owner, field_name = key.split("_", 1)
            if owner == "knowop":
                target = normalized.setdefault("knowop", {})
            else:
                target = normalized.setdefault(owner, {})
            assert isinstance(target, dict)
            target["repository" if field_name == "repo" else field_name] = raw_value
            continue
        if key.startswith("trackinizer_") and key.endswith("_repo"):
            name = key[len("trackinizer_") : -len("_repo")]
            targets = normalized.setdefault("trackinizer", {})
            assert isinstance(targets, dict)
            targets[name] = {"repository": raw_value}
            continue
        values[raw_key] = str(raw_value)

    normalized["values"] = values
    return normalized


__all__ = [
    "LocalKnowOpTarget",
    "LocalRuntimeData",
    "LocalRuntimeTarget",
    "load_local_runtime",
]
