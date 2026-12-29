"""Tests for the generic prompt definitions."""

from pathlib import Path

import pytest

from evalarium.experimental.gabriel.shared.prompts.prompt import (
    Prompt,
    PromptBlock,
    load_prompts,
)


def test_prompt_uses_named_blocks_in_mapping_order(tmp_path: Path) -> None:
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    config = Prompt.Config()
    config.blocks["first"] = first
    config.blocks["second"] = second

    prompt = config.make()

    assert [block.path for block in prompt.blocks] == [first, second]
    assert [block.separator_before for block in prompt.blocks] == ["\n\n", "\n\n"]


def test_prompt_keeps_a_custom_separator(tmp_path: Path) -> None:
    path = tmp_path / "role.md"
    block = PromptBlock.Config()
    block.path = path
    block.separator_before = "\n"
    config = Prompt.Config()
    config.blocks["role"] = block

    prompt = config.make()

    assert prompt.blocks[0].path == path
    assert prompt.blocks[0].separator_before == "\n"


def test_prompt_block_requires_a_path() -> None:
    with pytest.raises(ValueError, match="path must be set"):
        PromptBlock.Config().make()


def test_load_prompts_joins_one_prompt_in_block_order(tmp_path: Path) -> None:
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    first.write_text("first")
    second.write_text("second")
    second_block = PromptBlock.Config()
    second_block.path = second
    second_block.separator_before = "|\n\n"
    config = Prompt.Config()
    config.blocks["first"] = first
    config.blocks["second"] = second_block

    assert load_prompts(config.make()) == ("first|\n\nsecond", (first, second))


def test_load_prompts_keeps_the_separator_between_prompts(tmp_path: Path) -> None:
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    first.write_text("first")
    second.write_text("second")
    campaign = Prompt.Config()
    campaign.blocks["campaign"] = first
    second_block = PromptBlock.Config()
    second_block.path = second
    second_block.separator_before = "||"
    evaluation = Prompt.Config()
    evaluation.blocks["eval"] = second_block

    rendered, sources = load_prompts(campaign.make(), evaluation.make())

    assert rendered == "first||second"
    assert sources == (first, second)


def test_load_prompts_skips_missing_prompts_and_files(tmp_path: Path) -> None:
    missing = tmp_path / "missing.md"
    present = tmp_path / "present.md"
    present.write_text("present")
    config = Prompt.Config()
    config.blocks["missing"] = missing
    config.blocks["present"] = present

    assert load_prompts(None, config.make()) == ("present", (present,))


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
