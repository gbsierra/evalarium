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
    CampaignBenchmarkPipelineExecutor,
    CollectorProtocol,
    Evaluation,
    EvaluationRunner,
    ExecutorProtocol,
    NoOpExecutor,
    PassthroughCollector,
)
from evalarium.experimental.gabriel.evals.core.reporting import (
    EvaluationComparison,
    build_comparison,
)


__all__ = [
    "BenchmarkRunExecutor",
    "CampaignBenchmarkPipelineExecutor",
    "CandidateManifest",
    "CollectorProtocol",
    "Evaluation",
    "EvaluationComparison",
    "EvaluationRunner",
    "EvaluationRun",
    "ExecutionPlan",
    "ExecutorProtocol",
    "IntegrationBinding",
    "NoOpExecutor",
    "PassthroughCollector",
    "EvaluationExecution",
    "aggregate_status",
    "build_comparison",
]
