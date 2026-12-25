"""Tests for rendering declared prompt blocks."""

from pathlib import Path

from evalarium.experimental.gabriel.shared.prompts.definition.prompt import (
    Prompt,
    PromptBlock,
)
from evalarium.experimental.gabriel.shared.prompts.render import (
    render_prompts,
)


def _block(path: Path, *, separator: str = "\n\n") -> PromptBlock.Config:
    config = PromptBlock.Config()
    config.path = path
    config.separator_before = separator
    return config


def test_render_prompts_joins_one_prompt_in_block_order(tmp_path: Path) -> None:
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    first.write_text("first")
    second.write_text("second")
    config = Prompt.Config()
    config.blocks["first"] = _block(first)
    config.blocks["second"] = _block(second, separator="|\n\n")

    assert render_prompts(config.make()) == ("first|\n\nsecond", (first, second))


def test_render_prompts_keeps_the_separator_between_prompts(tmp_path: Path) -> None:
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    first.write_text("first")
    second.write_text("second")
    campaign = Prompt.Config()
    campaign.blocks["campaign"] = _block(first)
    evaluation = Prompt.Config()
    evaluation.blocks["eval"] = _block(second, separator="||")

    rendered, sources = render_prompts(campaign.make(), evaluation.make())

    assert rendered == "first||second"
    assert sources == (first, second)


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
