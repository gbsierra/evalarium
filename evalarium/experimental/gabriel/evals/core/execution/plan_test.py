from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from evalarium.experimental.gabriel.evals.core.execution.plan import (
    ExecutionPlan,
    runtime_session_env,
)
from evalarium.experimental.gabriel.shared.runtime import (
    NativeCheckout,
    TrackinizerGraph,
)


def _plan() -> ExecutionPlan:
    return ExecutionPlan(
        campaigns={},
        run_id="r",
        output_dir=Path("out"),
        rendered_prompt="p",
        prompt_sources=("a.md",),
        prompt_sha256=None,
        skill_sources=(),
        skill_digests={},
        launcher_env={"A": "1"},
        session_env={},
        timeout_seconds=None,
        native_revisions={},
        selected_target=None,
    )


def test_a_plan_defaults_its_optional_provenance() -> None:
    plan = _plan()

    assert plan.input_digests == {}
    assert plan.integrations == {}
    assert plan.base_config_sha256 is None
    assert plan.resolved_config_sha256 is None


def test_plans_do_not_share_their_default_digests() -> None:
    plan = _plan()

    assert replace(plan, run_id="s").run_id == "s"
    assert _plan().input_digests is not plan.input_digests


def test_runtime_session_env_is_empty_without_a_target_or_priml() -> None:
    assert runtime_session_env(_plan()) == {}


def test_runtime_session_env_uses_the_selected_trax_invocation() -> None:
    target = TrackinizerGraph.Config()
    target.name = "g"
    made = target.make()
    made.trax_command = ("trax",)

    env = runtime_session_env(replace(_plan(), selected_target=made))

    assert env["TRAX_EXECUTABLE"] == made.trax_invocation()
    assert "PRIML_RESULT_RUNNER" not in env


def test_runtime_session_env_builds_the_priml_runner() -> None:
    priml = NativeCheckout.Config()
    priml.owner = "priml"
    priml.revision = "local"
    made = priml.make()
    made.repository = Path("/repo/priml")
    made.python = Path("/usr/bin/python3")

    env = runtime_session_env(replace(_plan(), native_runtimes={"priml": made}))

    assert env["PRIML_RESULT_RUNNER"].endswith("-m priml")
    assert "/repo/priml" in env["PRIML_RESULT_RUNNER"]


def test_runtime_session_env_requires_a_priml_interpreter() -> None:
    priml = NativeCheckout.Config()
    priml.owner = "priml"
    priml.revision = "local"

    with pytest.raises(ValueError, match="python or executable"):
        runtime_session_env(replace(_plan(), native_runtimes={"priml": priml.make()}))


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
