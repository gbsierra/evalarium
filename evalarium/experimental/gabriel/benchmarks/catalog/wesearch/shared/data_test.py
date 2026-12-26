from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data import (
    data_root,
)


if TYPE_CHECKING:
    from pathlib import Path


def test_the_data_root_variable_wins(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("REKURSIV_DATA_DIR", str(tmp_path))

    assert (
        data_root("web_knowledge_access")
        == (tmp_path / "wesearch" / "web_knowledge_access").resolve()
    )


@pytest.mark.parametrize("value", ["", None])
def test_the_data_root_defaults_to_the_user_cache(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    value: str | None,
) -> None:
    monkeypatch.setattr(
        "evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data.cache_dir",
        lambda: tmp_path,
    )
    if value is None:
        monkeypatch.delenv("REKURSIV_DATA_DIR", raising=False)
    else:
        monkeypatch.setenv("REKURSIV_DATA_DIR", value)

    assert (
        data_root("agentic_research")
        == (
            tmp_path / "rekursiv-ai" / "evalarium" / "wesearch" / "agentic_research"
        ).resolve()
    )


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
