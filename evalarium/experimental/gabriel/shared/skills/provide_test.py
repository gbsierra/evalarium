"""Tests for Sagent session skill provision."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from evalarium.experimental.gabriel.shared.skills.catalog import (
    native_skill,
    required_native_skills,
)
from evalarium.experimental.gabriel.shared.skills.download import cached_skill_path
from evalarium.experimental.gabriel.shared.skills.provide import (
    SkillProvisionError,
    provide_session_skills,
)


if TYPE_CHECKING:
    from pathlib import Path


def test_provide_session_skills_installs_library_and_cached_native_skills(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REKURSIV_DATA_DIR", str(tmp_path / "cache"))

    def fake_ensure(names: tuple[str, ...]) -> tuple[Path, ...]:
        paths: list[Path] = []
        for skill in required_native_skills(names):
            destination = cached_skill_path(skill)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(f"name: {skill.name}\n", encoding="utf-8")
            paths.append(destination)
        return tuple(paths)

    monkeypatch.setattr(
        "evalarium.experimental.gabriel.shared.skills.provide.ensure_native_skills",
        fake_ensure,
    )
    campaign_skill = tmp_path / "record-experiment" / "SKILL.md"
    campaign_skill.parent.mkdir()
    campaign_skill.write_text("campaign skill\n", encoding="utf-8")
    remote_cwd = tmp_path / "remote"
    remote_cwd.mkdir()

    provided = provide_session_skills(
        output_dir=tmp_path / "run",
        native_skills=("trax-experiment", "configgle"),
        campaign_skill_paths=(campaign_skill,),
        remote_cwd=str(remote_cwd),
    )

    skills = provided.skills_dir
    assert (skills / "evalarium-record" / "SKILL.md").is_file()
    assert (skills / "trax" / "SKILL.md").is_file()
    assert (skills / "trax" / "experiment" / "SKILL.md").is_file()
    assert (skills / "configgle" / "SKILL.md").read_text(encoding="utf-8") == (
        "name: configgle\n"
    )
    assert (skills / "record-experiment" / "SKILL.md").read_text(
        encoding="utf-8",
    ) == "campaign skill\n"
    assert (remote_cwd / ".sagent" / "skills" / "evalarium" / "SKILL.md").is_file()
    assert str(skills / "configgle" / "SKILL.md") in provided.digests
    assert native_skill("configgle").name == "configgle"


def _no_native_skills(_names: tuple[str, ...]) -> tuple[Path, ...]:
    return ()


def test_provide_session_skills_requires_a_visible_remote_cwd(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "evalarium.experimental.gabriel.shared.skills.provide.ensure_native_skills",
        _no_native_skills,
    )

    with pytest.raises(SkillProvisionError, match="not visible here"):
        provide_session_skills(
            output_dir=tmp_path / "run",
            native_skills=(),
            remote_cwd=str(tmp_path / "missing-remote"),
        )


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
