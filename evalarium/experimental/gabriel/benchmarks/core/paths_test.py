from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from evalarium.experimental.gabriel.benchmarks.core.paths import resolve_data_root
from evalarium.lib.userdirs import cache_dir


if TYPE_CHECKING:
    from pathlib import Path


def test_the_data_root_variable_wins(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("REKURSIV_DATA_DIR", str(tmp_path))

    assert resolve_data_root("a", "b") == (tmp_path / "a" / "b").resolve()


@pytest.mark.parametrize("value", ["", None])
def test_the_data_root_defaults_to_the_user_cache(
    monkeypatch: pytest.MonkeyPatch,
    value: str | None,
) -> None:
    if value is None:
        monkeypatch.delenv("REKURSIV_DATA_DIR", raising=False)
    else:
        monkeypatch.setenv("REKURSIV_DATA_DIR", value)

    assert (
        resolve_data_root("a")
        == (cache_dir() / "rekursiv-ai" / "evalarium" / "a").resolve()
    )


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
