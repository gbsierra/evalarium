"""Sidecar tests for campaign workload contracts."""

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition.workload import (
    CampaignWorkload,
)


def test_workload_context() -> None:
    workload = CampaignWorkload(
        CampaignWorkload.Config(
            owner="priml",
            factory="priml.experiments:run",
            overrides=("batch_size",),
            result_path="result.json",
            primary_metric="score",
        ),
    )
    assert workload.as_context() == {
        "owner": "priml",
        "factory": "priml.experiments:run",
        "overrides": ["batch_size"],
        "result_path": "result.json",
        "primary_metric": "score",
    }


@pytest.mark.parametrize(
    "config",
    [
        CampaignWorkload.Config(owner="priml"),
        CampaignWorkload.Config(factory="priml.experiments:run"),
    ],
)
def test_workload_owner_and_factory_are_a_pair(config: CampaignWorkload.Config) -> None:
    with pytest.raises(ValueError, match="set together"):
        CampaignWorkload(config)


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
