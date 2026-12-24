"""Generic benchmark execution contracts and orchestration."""

from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    BenchmarkBatchEvaluator,
    BenchmarkBatchExecutor,
    BenchmarkCaseProvider,
    BenchmarkEvaluator,
    BenchmarkExecutionResult,
    BenchmarkExecutor,
    CaseEvaluationResult,
    PanelEvaluator,
    PanelExecutor,
    ProvenanceRecord,
    Record,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.providers import (
    ManifestCaseProvider,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.runner import (
    BenchmarkRun,
    run_benchmark,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.stateful import (
    EvaluatorGold,
    IsolatedCasePair,
    StatefulMemoryBackend,
    StatefulQueryResponse,
    TreatmentInput,
    assert_no_forbidden_keys,
)
from evalarium.experimental.gabriel.benchmarks.core.reporting.reports import (
    BenchmarkReport,
    PanelReport,
    build_benchmark_report,
)


__all__ = [
    "BenchmarkBatchEvaluator",
    "BenchmarkBatchExecutor",
    "BenchmarkCaseProvider",
    "BenchmarkEvaluator",
    "BenchmarkExecutionResult",
    "BenchmarkExecutor",
    "BenchmarkReport",
    "BenchmarkRun",
    "CaseEvaluationResult",
    "EvaluatorGold",
    "IsolatedCasePair",
    "ManifestCaseProvider",
    "PanelEvaluator",
    "PanelExecutor",
    "PanelReport",
    "ProvenanceRecord",
    "Record",
    "StatefulMemoryBackend",
    "StatefulQueryResponse",
    "TreatmentInput",
    "assert_no_forbidden_keys",
    "build_benchmark_report",
    "run_benchmark",
]
