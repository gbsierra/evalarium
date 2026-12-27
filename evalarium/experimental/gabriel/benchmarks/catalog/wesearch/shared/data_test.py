from __future__ import annotations

from typing import TYPE_CHECKING

import sys

import pytest

from evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data import (
    data_root,
    ensure_wesearch_on_path,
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


def test_a_later_checkout_replaces_the_imported_wesearch(tmp_path: Path) -> None:
    first = _wesearch_checkout(tmp_path / "first", "one")
    second = _wesearch_checkout(tmp_path / "second", "two")
    previous = {
        name: module
        for name, module in sys.modules.items()
        if name == "wesearch" or name.startswith("wesearch.")
    }
    try:
        assert ensure_wesearch_on_path(first) == first.resolve()
        imported = __import__("wesearch")
        assert imported.MARKER == "one"

        assert ensure_wesearch_on_path(second) == second.resolve()
        imported = __import__("wesearch")
        assert imported.MARKER == "two"
    finally:
        for name in [
            module
            for module in sys.modules
            if module == "wesearch" or module.startswith("wesearch.")
        ]:
            del sys.modules[name]
        sys.modules.update(previous)


def _wesearch_checkout(root: Path, marker: str) -> Path:
    package = root / "wesearch"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(f"MARKER = {marker!r}\n", encoding="utf-8")
    return root


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
