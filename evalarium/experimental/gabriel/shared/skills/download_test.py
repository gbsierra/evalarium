"""Tests for native skill download and cache lookup."""

from __future__ import annotations

from pathlib import Path

import pytest

from evalarium.experimental.gabriel.shared.skills.catalog import (
    github_url,
    native_skill,
    required_native_skills,
)
from evalarium.experimental.gabriel.shared.skills.download import (
    SkillDownloadError,
    cached_skill_path,
    ensure_native_skills,
    skills_root,
)


def test_github_url_reads_main() -> None:
    skill = native_skill("trax")
    assert github_url(skill) == (
        "https://raw.githubusercontent.com/rekursiv-ai/trackinizer/"
        "main/trackinizer/trax/docs/skills/trax/SKILL.md"
    )


def test_required_native_skills_adds_trax_for_a_kind_skill() -> None:
    names = tuple(skill.name for skill in required_native_skills(("trax-experiment",)))
    assert names == ("trax", "trax-experiment")


def test_ensure_native_skills_downloads_from_main(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REKURSIV_DATA_DIR", str(tmp_path / "cache"))
    downloaded: list[str] = []

    def fake_download(url: str, destination: Path) -> None:
        downloaded.append(url)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(f"skill from {url}\n", encoding="utf-8")

    monkeypatch.setattr(
        "evalarium.experimental.gabriel.shared.skills.download.download_file",
        fake_download,
    )

    first = ensure_native_skills(("configgle",))
    second = ensure_native_skills(("configgle",))

    assert first == second
    assert first[0] == cached_skill_path(native_skill("configgle"))
    assert first[0].read_text(encoding="utf-8").startswith("skill from ")
    assert downloaded == [
        "https://raw.githubusercontent.com/rekursiv-ai/configgle/main/docs/SKILL.md",
        "https://raw.githubusercontent.com/rekursiv-ai/configgle/main/docs/SKILL.md",
    ]
    assert skills_root() == (tmp_path / "cache" / "skills").resolve()


def test_ensure_native_skills_refuses_a_checkout_destination(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = Path(__file__).resolve().parents[5]
    monkeypatch.setenv("REKURSIV_DATA_DIR", str(repo / "data"))

    with pytest.raises(SkillDownloadError, match="outside the Evalarium checkout"):
        ensure_native_skills(("trax",))


def test_unknown_native_skill_is_rejected() -> None:
    with pytest.raises(KeyError, match="unknown native skill"):
        required_native_skills(("not-a-skill",))


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
