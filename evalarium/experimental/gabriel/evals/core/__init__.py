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
from evalarium.experimental.gabriel.evals.core.execution.contracts import (
    CollectorProtocol,
    ExecutorProtocol,
)
from evalarium.experimental.gabriel.evals.core.execution.evaluation import (
    Evaluation,
    EvaluationRunner,
    NoOpExecutor,
    PassthroughCollector,
)
from evalarium.experimental.gabriel.evals.core.reporting import (
    EvaluationComparison,
    build_comparison,
)


__all__ = [
    "BenchmarkRunExecutor",
    "CandidateManifest",
    "CollectorProtocol",
    "Evaluation",
    "EvaluationComparison",
    "EvaluationExecution",
    "EvaluationRun",
    "EvaluationRunner",
    "ExecutionPlan",
    "ExecutorProtocol",
    "IntegrationBinding",
    "NoOpExecutor",
    "PassthroughCollector",
    "aggregate_status",
    "build_comparison",
]
