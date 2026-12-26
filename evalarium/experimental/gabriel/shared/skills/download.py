"""Download native skills from GitHub ``main`` into the operator cache.

Skill bodies stay outside Git. Each launch fetches the current file from
the owning repository's ``main`` branch.
"""

from __future__ import annotations

from pathlib import Path

import os

import httpx

from evalarium.experimental.gabriel.shared.skills.catalog import (
    NativeSkill,
    github_url,
    required_native_skills,
)
from evalarium.lib.userdirs import cache_dir


class SkillDownloadError(RuntimeError):
    """A needed native skill could not be downloaded."""


def skills_root() -> Path:
    """Return the operator-local cache root for downloaded native skills.

    ``REKURSIV_DATA_DIR`` selects the shared root when it is set. Otherwise,
    skills live below the user's cache directory.
    """
    base = os.environ.get("REKURSIV_DATA_DIR", "")
    root = (
        Path(base).expanduser() if base else cache_dir() / "rekursiv-ai" / "evalarium"
    )
    return (root / "skills").resolve()


def cached_skill_path(skill: NativeSkill) -> Path:
    """Return the cache path for one native skill file."""
    return skills_root() / skill.owner / skill.revision / skill.install_path


def ensure_native_skills(names: tuple[str, ...]) -> tuple[Path, ...]:
    """Download the declared native skills from GitHub ``main``."""
    _refuse_repo_destination(skills_root())
    paths: list[Path] = []
    for skill in required_native_skills(names):
        destination = cached_skill_path(skill)
        download_file(github_url(skill), destination)
        if not destination.is_file():
            raise SkillDownloadError(
                f"native skill {skill.name!r} is missing after download",
            )
        paths.append(destination)
    return tuple(paths)


def download_file(url: str, destination: Path) -> None:
    """Stream one public skill file to ``destination``."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    try:
        with (
            httpx.Client(follow_redirects=True, timeout=60.0) as client,
            client.stream("GET", url) as response,
            partial.open("wb") as handle,
        ):
            response.raise_for_status()
            for chunk in response.iter_bytes():
                handle.write(chunk)
        partial.replace(destination)
    except (httpx.HTTPError, OSError) as error:
        partial.unlink(missing_ok=True)
        raise SkillDownloadError(f"download failed for {url}: {error}") from error


def _refuse_repo_destination(path: Path) -> None:
    repo = _evalarium_root()
    if repo is None:
        return
    try:
        path.resolve().relative_to(repo)
    except ValueError:
        return
    raise SkillDownloadError(
        "downloaded native skills must stay outside the Evalarium checkout",
    )


def _evalarium_root() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").is_file() and (parent / ".git").exists():
            return parent
    return None


__all__ = [
    "SkillDownloadError",
    "cached_skill_path",
    "download_file",
    "ensure_native_skills",
    "skills_root",
]
