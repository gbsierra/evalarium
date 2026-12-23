from __future__ import annotations

from typing import TYPE_CHECKING

import json

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition.local import (
    load_local_runtime,
)


if TYPE_CHECKING:
    from pathlib import Path


def test_known_keys_bind_fields_and_others_keep_their_case(tmp_path: Path) -> None:
    path = tmp_path / "runtime.local.json"
    path.write_text(
        json.dumps(
            {
                "Scratch_Dir": "/s",
                "priml_repo": "/p",
                "knowop_host": None,
                "Custom": 3,
                "values": "v",
                "skip": None,
            },
        ),
    )

    data = load_local_runtime(path)

    assert data.scratch_dir == "/s"
    assert data.priml.repository == "/p"
    assert data.values == {"Custom": "3", "values": "v"}


def test_grouped_runtime_manifest_loads_nested_targets(tmp_path: Path) -> None:
    path = tmp_path / "runtime.local.json"
    path.write_text(
        json.dumps(
            {
                "knowop": {"host": "gpu-host", "python": "/knowop/python"},
                "priml": {"repository": "/priml", "revision": "abc123"},
                "trackinizer": {
                    "baseline": {"repository": "/trackinizer-baseline"},
                },
            },
        ),
    )

    data = load_local_runtime(path)

    assert data.knowop.host == "gpu-host"
    assert data.knowop.python == "/knowop/python"
    assert data.priml.repository == "/priml"
    assert data.priml.revision == "abc123"
    assert data.trackinizer["baseline"].repository == "/trackinizer-baseline"


def test_the_root_must_be_a_mapping(tmp_path: Path) -> None:
    path = tmp_path / "runtime.local.json"
    path.write_text("[]")

    with pytest.raises(TypeError, match="must be a mapping"):
        load_local_runtime(path)


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
