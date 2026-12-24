"""Persisted evaluation handoffs and run records."""

from evalarium.experimental.gabriel.evals.core.evidence.candidates import (
    CandidateManifest,
)
from evalarium.experimental.gabriel.evals.core.evidence.runs import (
    EvaluationExecution,
    EvaluationRun,
    aggregate_status,
)


__all__ = [
    "CandidateManifest",
    "EvaluationExecution",
    "EvaluationRun",
    "aggregate_status",
]
