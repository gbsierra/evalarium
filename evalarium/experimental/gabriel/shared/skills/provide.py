"""Assemble Evalarium and native skills onto a Sagent session load path."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

import shutil

from evalarium.experimental.gabriel.shared.lib.files import sha256
from evalarium.experimental.gabriel.shared.skills.catalog import (
    LIBRARY_SKILLS,
    required_native_skills,
)
from evalarium.experimental.gabriel.shared.skills.download import (
    cached_skill_path,
    ensure_native_skills,
)


_LIBRARY_ROOT: Final[Path] = Path(__file__).resolve().parents[2] / "skills"


class SkillProvisionError(RuntimeError):
    """The session cannot see the skills this evaluation needs."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ProvidedSkills:
    """Skill folder installed for one Sagent session, with receipt hashes."""

    skills_dir: Path
    sources: tuple[str, ...]
    digests: dict[str, str]


def provide_session_skills(
    *,
    output_dir: Path,
    native_skills: tuple[str, ...],
    campaign_skill_paths: tuple[Path, ...] = (),
    remote_cwd: str = "",
) -> ProvidedSkills:
    """Install library, native, and campaign skills for one Sagent session.

    Skills are written to ``output_dir/.sagent/skills``. A remote session whose
    host-side cwd is visible here also receives that folder, because Sagent
    loads ``.sagent/skills`` from the directory it started in.
    """
    skills_dir = output_dir / ".sagent" / "skills"
    if skills_dir.exists():
        shutil.rmtree(skills_dir)
    skills_dir.mkdir(parents=True, exist_ok=True)
    sources = [
        _install_skill_dir(_LIBRARY_ROOT / name, skills_dir / name)
        for name in LIBRARY_SKILLS
    ]
    ensure_native_skills(native_skills)
    for skill in required_native_skills(native_skills):
        cached = cached_skill_path(skill)
        destination = skills_dir / skill.install_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cached, destination)
        sources.append(destination)
    sources.extend(
        _install_campaign_skill(path, skills_dir) for path in campaign_skill_paths
    )
    if remote_cwd:
        _install_remote_skills(skills_dir, Path(remote_cwd))
    unique = tuple(dict.fromkeys(sources))
    return ProvidedSkills(
        skills_dir=skills_dir,
        sources=tuple(str(path) for path in unique),
        digests={str(path): sha256(path) for path in unique if path.is_file()},
    )


def _install_skill_dir(source: Path, destination: Path) -> Path:
    skill_file = source / "SKILL.md"
    if not skill_file.is_file():
        raise SkillProvisionError(f"Evalarium library skill is missing: {skill_file}")
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copy2(skill_file, destination / "SKILL.md")
    return destination / "SKILL.md"


def _install_campaign_skill(path: Path, skills_dir: Path) -> Path:
    if path.is_file():
        folder = path.parent.name if path.name == "SKILL.md" else path.stem
        destination = skills_dir / folder / "SKILL.md"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        return destination
    source = path / "SKILL.md"
    if not source.is_file():
        raise SkillProvisionError(f"campaign skill is missing: {path}")
    destination = skills_dir / path.name / "SKILL.md"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    return destination


def _install_remote_skills(skills_dir: Path, remote_cwd: Path) -> None:
    if not remote_cwd.is_dir():
        raise SkillProvisionError(
            "remote Sagent cwd is not visible here, so native skills cannot be "
            f"installed: {remote_cwd}",
        )
    destination = remote_cwd / ".sagent" / "skills"
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(skills_dir, destination)


__all__ = [
    "ProvidedSkills",
    "SkillProvisionError",
    "provide_session_skills",
]
