from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from evalarium.experimental.gabriel.evals.core.execution.contracts import PreparedRun
from evalarium.experimental.gabriel.evals.core.execution.prepared_run import (
    checkout_pythonpath,
    runtime_session_env,
)
from evalarium.experimental.gabriel.shared.runtime import (
    TrackinizerGraph,
)


def _prepared_run() -> PreparedRun:
    return PreparedRun(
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


def test_a_prepared_run_defaults_its_optional_provenance() -> None:
    prepared_run = _prepared_run()

    assert prepared_run.input_digests == {}
    assert prepared_run.base_config_sha256 is None
    assert prepared_run.resolved_config_sha256 is None


def test_prepared_runs_do_not_share_their_default_digests() -> None:
    prepared_run = _prepared_run()

    assert replace(prepared_run, run_id="s").run_id == "s"
    assert _prepared_run().input_digests is not prepared_run.input_digests


def test_runtime_session_env_is_empty_without_a_target() -> None:
    assert runtime_session_env(_prepared_run()) == {}


def test_runtime_session_env_uses_the_selected_trax_invocation() -> None:
    target = TrackinizerGraph.Config()
    target.name = "g"
    made = target.make()
    made.trax_command = ("trax",)

    env = runtime_session_env(replace(_prepared_run(), selected_target=made))

    assert env["TRAX_EXECUTABLE"] == made.trax_invocation()


def test_runtime_session_env_names_the_chosen_checkouts() -> None:
    env = runtime_session_env(
        replace(
            _prepared_run(),
            native_repositories={
                "priml": Path("/priml"),
                "wesearch": Path("/wesearch"),
            },
        ),
    )

    assert env["PRIML_REPO"] == "/priml"
    assert env["WESEARCH_REPO"] == "/wesearch"


def test_checkout_pythonpath_names_sagent_then_wesearch(tmp_path: Path) -> None:
    sagent = tmp_path / "sagent"
    wesearch = tmp_path / "wesearch"
    sagent.mkdir()
    wesearch.mkdir()

    path = checkout_pythonpath({"sagent": sagent, "wesearch": wesearch})

    assert path.split(":")[:2] == [str(sagent.resolve()), str(wesearch.resolve())]


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
