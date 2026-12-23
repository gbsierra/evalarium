from __future__ import annotations

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.campaigns.core.definition.workload import (
    CampaignWorkload,
)


def _campaign() -> Campaign.Config:
    config = Campaign.Config()
    config.name = "c"
    config.description = "d"
    config.workload = CampaignWorkload.Config(owner="priml", factory="m:f")
    return config


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("name", "name and description"),
        ("description", "name and description"),
    ],
)
def test_a_campaign_needs_its_identity(field: str, message: str) -> None:
    config = _campaign()
    setattr(config, field, " ")

    with pytest.raises(ValueError, match=message):
        config.make()


def test_a_campaign_keeps_its_config() -> None:
    campaign = _campaign().make()

    assert (campaign.name, campaign.description) == ("c", "d")
    assert campaign.workload is not None
    assert (campaign.workload.owner, campaign.workload.factory) == ("priml", "m:f")


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
