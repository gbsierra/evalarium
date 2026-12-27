"""Solver-visible WCXB case ids and questions path."""

from __future__ import annotations

from pathlib import Path


PROOF_CASE_IDS = "2869,0361,0537"
QUESTIONS_PATH = Path(__file__).resolve().parent / "inputs" / "questions.json"


__all__ = ["PROOF_CASE_IDS", "QUESTIONS_PATH"]
