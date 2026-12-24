"""Domain-neutral evaluation composition and execution contracts."""

from evalarium.experimental.gabriel.evals.core.definition import (
    IntegrationBinding,
    TreatmentFactor,
    TreatmentSpec,
)
from evalarium.experimental.gabriel.evals.core.evidence import (
    CandidateManifest,
    EvaluationRun,
    TreatmentRun,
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
    EvaluationProtocolRunner,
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
    "EvaluationProtocolRunner",
    "EvaluationRun",
    "ExecutionPlan",
    "ExecutorProtocol",
    "IntegrationBinding",
    "NoOpExecutor",
    "PassthroughCollector",
    "TreatmentFactor",
    "TreatmentRun",
    "TreatmentSpec",
    "aggregate_status",
    "build_comparison",
]
