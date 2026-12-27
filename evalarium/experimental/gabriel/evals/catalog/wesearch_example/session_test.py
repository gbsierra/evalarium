"""Sidecar tests for the WeSearch WCXB session environment."""

from pathlib import Path

from evalarium.experimental.gabriel.evals.catalog.wesearch_example.experiments import (
    wcxb,
)
from evalarium.experimental.gabriel.evals.catalog.wesearch_example.session import (
    PROOF_CASE_IDS,
    QUESTIONS_PATH,
)
from evalarium.experimental.gabriel.evals.core.execution.launch import (
    stamp_run_identity,
)
from evalarium.experimental.gabriel.evals.core.execution.prepared_run import prepare_run


def test_wcxb_prepare_run_declares_per_case_result_dir(tmp_path: Path) -> None:
    config = wcxb()
    stamp_run_identity(
        config,
        "evalarium.experimental.gabriel.evals.catalog."
        "wesearch_example.experiments.wcxb",
    )
    prepared_run = prepare_run(config.make(), run_id="r", output_dir=tmp_path)
    result_dir = prepared_run.output_dir / "wcxb-pages"
    assert prepared_run.session_env["WESEARCH_CASE_IDS"] == PROOF_CASE_IDS
    assert PROOF_CASE_IDS == "2869,0361,0537"
    assert prepared_run.session_env["WESEARCH_QUESTIONS_PATH"] == str(QUESTIONS_PATH)
    assert prepared_run.session_env["WESEARCH_RESULT_DIR"] == str(result_dir)
    assert result_dir.is_dir()


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
