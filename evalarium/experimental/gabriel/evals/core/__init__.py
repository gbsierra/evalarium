"""Domain-neutral evaluation composition and execution contracts."""

from evalarium.experimental.gabriel.evals.core.definition import (
    IntegrationBinding,
)
from evalarium.experimental.gabriel.evals.core.evidence import (
    CandidateManifest,
    EvaluationExecution,
    EvaluationRun,
    aggregate_status,
)
from evalarium.experimental.gabriel.evals.core.execution import (
    BenchmarkRunExecutor,
    ExecutionPlan,
)
from evalarium.experimental.gabriel.evals.core.execution.evaluation import (
    Collector,
    Evaluation,
    Executor,
)
from evalarium.experimental.gabriel.evals.core.execution.runner import (
    EvaluationRunner,
)
from evalarium.experimental.gabriel.evals.core.reporting import (
    EvaluationComparison,
    build_comparison,
)


__all__ = [
    "BenchmarkRunExecutor",
    "CandidateManifest",
    "Collector",
    "Evaluation",
    "EvaluationComparison",
    "EvaluationExecution",
    "EvaluationRun",
    "EvaluationRunner",
    "ExecutionPlan",
    "Executor",
    "IntegrationBinding",
    "aggregate_status",
    "build_comparison",
]
