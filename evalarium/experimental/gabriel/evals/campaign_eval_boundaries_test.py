from pathlib import Path
from typing import Final

from evalarium.experimental.gabriel.campaigns.catalog.aircopbench.campaign import aircopbench
from evalarium.experimental.gabriel.evals.catalog.long_horizon_memory.experiments import (
    protocol as memory_protocol,
)
from evalarium.experimental.gabriel.evals.catalog.systemone_aircopbench.experiments import (
    baseline,
    protocol,
    systemone,
)


_CWD: Final[Path] = Path(__file__).resolve().parent

ROOT = _CWD.parent


def test_aircopbench_campaign_and_systemone_eval_have_separate_boundaries() -> None:
    campaign = ROOT / "campaigns" / "catalog" / "aircopbench"
    evaluation = ROOT / "evals" / "catalog" / "systemone_aircopbench"
    assert (campaign / "campaign.py").is_file()
    assert (campaign / "prompts" / "campaign.md").is_file()
    assert (evaluation / "experiments.py").is_file()
    assert baseline().make().treatment.name == "baseline"
    assert systemone().make().treatment.name == "systemone"


def test_systemone_protocol_declares_both_arms() -> None:
    evaluation = protocol().make()
    assert tuple(arm.name for arm in evaluation.treatments) == (
        "baseline",
        "systemone",
    )
    assert evaluation.treatment.name == "baseline"


def test_memory_protocol_declares_both_arms() -> None:
    evaluation = memory_protocol().make()
    assert tuple(arm.name for arm in evaluation.treatments) == (
        "no_memory",
        "trackinizer_graph",
    )


def test_aircopbench_campaign_contains_the_native_task_in_its_prompt() -> None:
    campaign = aircopbench().make()
    assert campaign.prompt is not None
    rendered, _ = campaign.prompt.render()
    assert "exp_smolvlm2_dev" in rendered


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
