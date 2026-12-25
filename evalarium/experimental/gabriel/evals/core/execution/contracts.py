"""Typed contracts between an evaluation and its execution components."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from evalarium.experimental.gabriel.campaigns.core.execution.runtime.results import ExecutionResult

if TYPE_CHECKING:
    from evalarium.experimental.gabriel.evals.core.execution.evaluation import Evaluation
    from evalarium.experimental.gabriel.evals.core.execution.plan import ExecutionPlan


@runtime_checkable
class ExecutorProtocol(Protocol):
    """Backend that performs one resolved evaluation run."""

    def execute(self, eval_run: Evaluation, *, run_id: str, plan: ExecutionPlan | None = None) -> ExecutionResult: ...


@runtime_checkable
class CollectorProtocol(Protocol):
    """Component that normalizes an execution into the evaluation receipt."""

    def collect(self, eval_run: Evaluation, *, execution: ExecutionResult, run_id: str) -> ExecutionResult: ...


__all__ = ["CollectorProtocol", "ExecutorProtocol"]
