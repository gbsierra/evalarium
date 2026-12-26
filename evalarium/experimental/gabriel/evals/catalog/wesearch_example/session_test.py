"""Sidecar tests for the WeSearch WCXB session environment."""

from pathlib import Path

from evalarium.experimental.gabriel.evals.catalog.wesearch_example.session import (
    PROOF_CASE_IDS,
    QUESTIONS_PATH,
    wcxb_session_env,
)
from evalarium.experimental.gabriel.evals.core.execution.prepared_run import PreparedRun


def test_wcxb_session_env_declares_per_case_result_dir(tmp_path: Path) -> None:
    prepared_run = PreparedRun(
        campaigns={},
        run_id="r",
        output_dir=tmp_path,
        rendered_prompt="p",
        prompt_sources=("a.md",),
        prompt_sha256=None,
        skill_sources=(),
        skill_digests={},
        launcher_env={},
        session_env={},
        timeout_seconds=None,
        native_revisions={},
        selected_target=None,
    )
    env = wcxb_session_env(prepared_run)
    result_dir = tmp_path / "wcxb-pages"
    assert env["WESEARCH_CASE_IDS"] == PROOF_CASE_IDS
    assert PROOF_CASE_IDS == "2869,0361,0537"
    assert env["WESEARCH_QUESTIONS_PATH"] == str(QUESTIONS_PATH)
    assert env["WESEARCH_RESULT_DIR"] == str(result_dir)
    assert result_dir.is_dir()


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
