from pathlib import Path
from typing import Final

from evalarium.experimental.gabriel.campaigns.catalog.aircopbench.campaign import (
    aircopbench,
)
from evalarium.experimental.gabriel.evals.catalog.systemone_aircopbench.experiments import (
    baseline,
    protocol,
    systemone,
)
from evalarium.experimental.gabriel.evals.core.execution.launch import (
    stamp_run_identity,
)
from evalarium.experimental.gabriel.shared.prompts import (
    render_prompts,
)


_CWD: Final[Path] = Path(__file__).resolve().parent

ROOT = _CWD.parent


def test_aircopbench_campaign_and_systemone_eval_have_separate_boundaries() -> None:
    campaign = ROOT / "campaigns" / "catalog" / "aircopbench"
    evaluation = ROOT / "evals" / "catalog" / "systemone_aircopbench"
    assert (campaign / "campaign.py").is_file()
    assert (campaign / "prompts" / "campaign.md").is_file()
    assert (evaluation / "experiments.py").is_file()
    baseline_evaluation = baseline()
    systemone_evaluation = systemone()
    stamp_run_identity(
        baseline_evaluation,
        "evalarium.experimental.gabriel.evals.catalog."
        "systemone_aircopbench.experiments.baseline",
    )
    stamp_run_identity(
        systemone_evaluation,
        "evalarium.experimental.gabriel.evals.catalog."
        "systemone_aircopbench.experiments.systemone",
    )
    assert baseline_evaluation.make().name == "systemone_aircopbench.baseline"
    assert systemone_evaluation.make().name == "systemone_aircopbench.systemone"


def test_systemone_protocol_declares_both_arms() -> None:
    stamped = []
    for factory_name, config in zip(
        ("baseline", "systemone"),
        protocol(),
        strict=True,
    ):
        stamp_run_identity(
            config,
            "evalarium.experimental.gabriel.evals.catalog."
            f"systemone_aircopbench.experiments.{factory_name}",
        )
        stamped.append(config.name)
    assert tuple(stamped) == (
        "systemone_aircopbench.baseline",
        "systemone_aircopbench.systemone",
    )


def test_aircopbench_campaign_contains_the_native_task_in_its_prompt() -> None:
    campaign = aircopbench().make()
    assert campaign.prompt is not None
    rendered, _ = render_prompts(campaign.prompt)
    assert "exp_smolvlm2_dev" in rendered


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
