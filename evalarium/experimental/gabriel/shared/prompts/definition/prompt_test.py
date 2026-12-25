"""Tests for the generic prompt definitions."""

from pathlib import Path

import pytest

from evalarium.experimental.gabriel.shared.prompts.definition.prompt import (
    Prompt,
    PromptBlock,
)


def _block(path: Path) -> PromptBlock.Config:
    config = PromptBlock.Config()
    config.path = path
    return config


def test_prompt_uses_named_blocks_in_mapping_order(tmp_path: Path) -> None:
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    config = Prompt.Config()
    config.blocks["first"] = _block(first)
    config.blocks["second"] = _block(second)

    prompt = config.make()

    assert [block.path for block in prompt.blocks] == [first, second]


def test_prompt_block_requires_a_path() -> None:
    with pytest.raises(ValueError, match="path must be set"):
        PromptBlock.Config().make()


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
