"""Domain-neutral evaluation composition and execution contracts."""

from evalarium.experimental.gabriel.campaigns.core.definition import (
    CampaignWorkload,
    ResearchProblem,
)
from evalarium.experimental.gabriel.evals.core.config import (
    BenchmarkRunExecutor,
    CampaignBenchmarkPipelineExecutor,
    CollectorProtocol,
    EvalComponent,
    Evaluation,
    EvaluationProtocolRunner,
    ExecutionPlan,
    ExecutorProtocol,
    IntegrationBinding,
    NoOpExecutor,
    PassthroughCollector,
    TreatmentFactor,
    TreatmentSpec,
)
from evalarium.experimental.gabriel.evals.core.evidence import CandidateManifest
from evalarium.experimental.gabriel.evals.core.reporting import (
    EvaluationComparison,
    build_comparison,
)
from evalarium.experimental.gabriel.evals.core.runs import (
    EvaluationRun,
    TreatmentRun,
    aggregate_status,
)


__all__ = [
    "BenchmarkRunExecutor",
    "CampaignBenchmarkPipelineExecutor",
    "CampaignWorkload",
    "CandidateManifest",
    "CollectorProtocol",
    "EvalComponent",
    "Evaluation",
    "EvaluationComparison",
    "EvaluationProtocolRunner",
    "EvaluationRun",
    "ExecutionPlan",
    "ExecutorProtocol",
    "IntegrationBinding",
    "NoOpExecutor",
    "PassthroughCollector",
    "ResearchProblem",
    "TreatmentFactor",
    "TreatmentRun",
    "TreatmentSpec",
    "aggregate_status",
    "build_comparison",
]
