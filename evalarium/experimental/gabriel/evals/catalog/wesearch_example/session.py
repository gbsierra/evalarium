"""Session environment for the WeSearch WCXB task."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from evalarium.experimental.gabriel.evals.core.execution.prepared_run import (
        PreparedRun,
    )


PROOF_CASE_IDS = "2869,0361,0537"
QUESTIONS_PATH = Path(__file__).resolve().parent / "inputs" / "questions.json"


def wcxb_session_env(prepared_run: PreparedRun) -> dict[str, str]:
    """Return solver-visible WCXB paths for the KnowOp session."""
    result_dir = prepared_run.output_dir / "wcxb-pages"
    result_dir.mkdir(parents=True, exist_ok=True)
    return {
        "WESEARCH_CASE_IDS": PROOF_CASE_IDS,
        "WESEARCH_QUESTIONS_PATH": str(QUESTIONS_PATH),
        "WESEARCH_RESULT_DIR": str(result_dir),
    }


__all__ = ["PROOF_CASE_IDS", "QUESTIONS_PATH", "wcxb_session_env"]
