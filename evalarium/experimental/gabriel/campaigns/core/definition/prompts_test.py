"""Tests for the generic prompt definitions."""

from pathlib import Path

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition.prompts import (
    Prompt,
    PromptBlock,
)


def _block(identifier: str, path: Path, *, separator: str = "\n\n") -> PromptBlock.Config:
    config = PromptBlock.Config()
    config.id = identifier
    config.path = path
    config.separator_before = separator
    return config


def test_prompt_uses_named_blocks_and_explicit_order(tmp_path: Path) -> None:
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    first.write_text("first")
    second.write_text("second")
    config = Prompt.Config()
    config.name = "example"
    config.blocks["second"] = _block("second", second, separator="|\n\n")
    config.blocks["first"] = _block("first", first)
    config.order = ("first", "second")

    prompt = config.make()

    assert [block.id for block in prompt.blocks] == ["first", "second"]
    assert prompt.render() == ("first|\n\nsecond", (first, second))


def test_prompt_rejects_unknown_block_in_order(tmp_path: Path) -> None:
    config = Prompt.Config()
    config.blocks["known"] = _block("known", tmp_path / "known.md")
    config.order = ("missing",)

    with pytest.raises(ValueError, match="not declared"):
        config.make()


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
