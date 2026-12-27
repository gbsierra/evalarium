"""Tests for Sagent session skill provision."""

from __future__ import annotations

from pathlib import Path

import pytest

from evalarium.experimental.gabriel.skills.core import provide
from evalarium.experimental.gabriel.skills.core.native import required_native_skills
from evalarium.experimental.gabriel.skills.core.provide import (
    SkillDownloadError,
    SkillProvisionError,
    provide_session_skills,
)


def test_required_native_skills_adds_trax_for_a_kind_skill() -> None:
    names = tuple(skill.name for skill in required_native_skills(("trax-experiment",)))
    assert names == ("trax", "trax-experiment")


def test_unknown_native_skill_is_rejected() -> None:
    with pytest.raises(KeyError, match="unknown native skill"):
        required_native_skills(("not-a-skill",))


def test_provide_session_skills_installs_catalog_native_and_campaign_skills(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REKURSIV_DATA_DIR", str(tmp_path / "cache"))
    downloaded: list[str] = []

    def fake_download(url: str, destination: Path) -> None:
        downloaded.append(url)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(f"skill from {url}\n", encoding="utf-8")

    monkeypatch.setattr(provide, "_download_file", fake_download)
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
    assert (skills / "evalarium" / "SKILL.md").is_file()
    assert (skills / "evalarium-evaluation" / "SKILL.md").is_file()
    assert (skills / "evalarium-record" / "SKILL.md").is_file()
    assert (skills / "trax" / "SKILL.md").is_file()
    assert (skills / "trax" / "experiment" / "SKILL.md").is_file()
    assert (
        (skills / "configgle" / "SKILL.md")
        .read_text(encoding="utf-8")
        .startswith(
            "skill from ",
        )
    )
    assert (skills / "record-experiment" / "SKILL.md").read_text(
        encoding="utf-8",
    ) == "campaign skill\n"
    assert (remote_cwd / ".sagent" / "skills" / "evalarium" / "SKILL.md").is_file()
    assert str(skills / "configgle" / "SKILL.md") in provided.digests
    assert downloaded == [
        (
            "https://raw.githubusercontent.com/rekursiv-ai/trackinizer/"
            "main/trackinizer/trax/docs/skills/trax/SKILL.md"
        ),
        (
            "https://raw.githubusercontent.com/rekursiv-ai/trackinizer/"
            "main/trackinizer/trax/docs/skills/trax/experiment/SKILL.md"
        ),
        "https://raw.githubusercontent.com/rekursiv-ai/configgle/main/docs/SKILL.md",
    ]
    cache_root = (tmp_path / "cache" / "skills").resolve()
    assert (cache_root / "configgle" / "main" / "configgle" / "SKILL.md").is_file()


def test_provide_session_skills_refuses_a_checkout_destination(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = Path(__file__).resolve().parents[5]
    monkeypatch.setenv("REKURSIV_DATA_DIR", str(repo / "data"))

    with pytest.raises(SkillDownloadError, match="outside the Evalarium checkout"):
        provide_session_skills(
            output_dir=tmp_path / "run",
            native_skills=("trax",),
        )


def test_provide_session_skills_copies_from_a_named_local_checkout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REKURSIV_DATA_DIR", str(tmp_path / "cache"))
    priml = tmp_path / "priml"
    skill = priml / "docs" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("local priml skill\n", encoding="utf-8")

    provided = provide_session_skills(
        output_dir=tmp_path / "run",
        native_skills=("priml",),
        repositories={"priml": priml},
    )

    installed = provided.skills_dir / "priml" / "SKILL.md"
    assert installed.read_text(encoding="utf-8") == "local priml skill\n"


def test_provide_session_skills_requires_a_visible_remote_cwd(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REKURSIV_DATA_DIR", str(tmp_path / "cache"))

    def fake_download(url: str, destination: Path) -> None:
        del url
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text("skill\n", encoding="utf-8")

    monkeypatch.setattr(provide, "_download_file", fake_download)

    with pytest.raises(SkillProvisionError, match="not visible here"):
        provide_session_skills(
            output_dir=tmp_path / "run",
            native_skills=(),
            remote_cwd=str(tmp_path / "missing-remote"),
        )


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
