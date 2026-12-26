from __future__ import annotations

from typing import TYPE_CHECKING

import json

from evalarium.experimental.gabriel.campaigns.core.execution.inputs import (
    list_campaign_input_recipe_files,
    read_campaign_input_recipe,
)


if TYPE_CHECKING:
    from pathlib import Path


def test_recipe_files_include_the_manifest_and_acquisition_files(
    tmp_path: Path,
) -> None:
    manifest = tmp_path / "manifest.json"
    acquisition = tmp_path / "acquisition.json"
    acquisition.write_text("{}", encoding="utf-8")
    manifest.write_text(
        json.dumps({"inputs": {"dataset": {"acquisition": acquisition.name}}}),
        encoding="utf-8",
    )

    assert list_campaign_input_recipe_files(manifest) == (manifest, acquisition)
    assert list_campaign_input_recipe_files(None) == ()
    assert read_campaign_input_recipe(manifest) == (
        f"# {manifest}\n{manifest.read_text(encoding='utf-8').strip()}\n\n"
        f"# {acquisition}\n{{}}"
    )
    assert read_campaign_input_recipe(None) == ""


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
