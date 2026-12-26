"""Reusable Oscillator campaign definition built with Configgle."""

# house-ignore[returns-section] -- Campaign factory returns a declarative Configgle object.

from __future__ import annotations

from pathlib import Path
from typing import Final

from evalarium.experimental.gabriel.campaigns.core.definition import Campaign
from evalarium.experimental.gabriel.shared.prompts import Prompt


_CAMPAIGN_DIR: Final[Path] = Path(__file__).resolve().parent


def oscillator() -> Campaign.Config:
    """Return the canonical Oscillator objective campaign configuration."""
    campaign = Campaign.Config()
    campaign.name = "oscillator"
    prompt = campaign.prompt = Prompt.Config()
    prompt.blocks["campaign"] = _CAMPAIGN_DIR / "prompts" / "campaign.md"
    return campaign


__all__ = ["oscillator"]
