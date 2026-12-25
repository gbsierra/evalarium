from __future__ import annotations

from typing import TYPE_CHECKING

import json

from evalarium.experimental.gabriel.campaigns.core.execution.inputs import (
    declared_input_paths,
)


if TYPE_CHECKING:
    from pathlib import Path


def test_declared_input_paths_include_the_manifest_and_local_acquisition_files(
    tmp_path: Path,
) -> None:
    manifest = tmp_path / "manifest.json"
    acquisition = tmp_path / "acquisition.json"
    acquisition.write_text("{}", encoding="utf-8")
    manifest.write_text(
        json.dumps({"inputs": {"dataset": {"acquisition": acquisition.name}}}),
        encoding="utf-8",
    )

    assert declared_input_paths(manifest) == (manifest, acquisition)
    assert declared_input_paths(None) == ()


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
