from __future__ import annotations

from typing import TYPE_CHECKING

import json

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign


if TYPE_CHECKING:
    from pathlib import Path


def _campaign() -> Campaign.Config:
    config = Campaign.Config()
    config.name = "c"
    config.description = "d"
    return config


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("name", "name and description"),
        ("description", "name and description"),
    ],
)
def test_a_campaign_needs_its_identity(field: str, message: str) -> None:
    config = _campaign()
    setattr(config, field, " ")

    with pytest.raises(ValueError, match=message):
        config.make()


def test_a_campaign_keeps_its_config() -> None:
    campaign = _campaign().make()

    assert (campaign.name, campaign.description) == ("c", "d")
    assert campaign.prompt is None


def test_a_campaign_discovers_manifest_and_local_acquisition_files(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.json"
    acquisition = tmp_path / "acquisition.json"
    acquisition.write_text("{}", encoding="utf-8")
    manifest.write_text(
        json.dumps({"inputs": {"dataset": {"acquisition": acquisition.name}}}),
        encoding="utf-8",
    )
    config = _campaign()
    config.input_manifest = manifest

    assert config.make().declared_input_paths() == (manifest, acquisition)


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
