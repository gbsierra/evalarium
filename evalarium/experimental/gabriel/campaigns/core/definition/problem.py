"""Reusable research-objective contracts owned by Evalarium."""
# pyright: reportAny=false, reportExplicitAny=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field
from typing import Any

from configgle import Fig


class ResearchProblem:
    """Typed contract for what a campaign or treatment is searching.

    This describes the objective and candidate boundary; it does not execute
    PriML, Sagent, or a benchmark. Those systems retain their own execution
    ownership.
    """

    class Config(Fig["ResearchProblem"]):
        name: str = ""
        objective: str = ""
        kind: str = "research"
        candidate_space: MutableMapping[str, Any] = field(default_factory=dict)
        mutable_paths: tuple[str, ...] = ()
        evaluator: str = ""
        primary_metric: str = ""
        result_path: str = ""

    def __init__(self, config: Config) -> None:
        if not config.name.strip() or not config.objective.strip():
            raise ValueError("research problem name and objective must not be empty")
        if not config.kind.strip():
            raise ValueError("research problem kind must not be empty")
        self.config = config
        self.name = config.name
        self.objective = config.objective
        self.kind = config.kind
        self.candidate_space = dict(config.candidate_space)
        self.mutable_paths = tuple(config.mutable_paths)
        self.evaluator = config.evaluator
        self.primary_metric = config.primary_metric
        self.result_path = config.result_path

    def as_context(self) -> dict[str, Any]:
        """Return prompt- and receipt-safe plain data.

        Returns:
          context: Plain research-problem fields for prompts and receipts.

        """
        return {
            "name": self.name,
            "objective": self.objective,
            "kind": self.kind,
            "candidate_space": dict(self.candidate_space),
            "mutable_paths": list(self.mutable_paths),
            "evaluator": self.evaluator,
            "primary_metric": self.primary_metric,
            "result_path": self.result_path,
        }


__all__ = ["ResearchProblem"]
