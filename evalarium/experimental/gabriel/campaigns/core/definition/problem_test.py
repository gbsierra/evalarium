"""Sidecar tests for research-problem contracts."""
# pyright: reportAny=false, reportExplicitAny=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from typing import Any

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition.problem import ResearchProblem


def test_research_problem_context() -> None:
    problem = ResearchProblem(
        ResearchProblem.Config(
            name="p",
            objective="o",
            kind="inference",
            candidate_space={"x": 1},
            mutable_paths=("x",),
            evaluator="e",
            primary_metric="score",
            result_path="result.json",
        ),
    )
    assert problem.as_context() == {
        "name": "p",
        "objective": "o",
        "kind": "inference",
        "candidate_space": {"x": 1},
        "mutable_paths": ["x"],
        "evaluator": "e",
        "primary_metric": "score",
        "result_path": "result.json",
    }


@pytest.mark.parametrize("field", ["name", "objective", "kind"])
def test_research_problem_requires_core_fields(field: str) -> None:
    values: dict[str, Any] = {"name": "p", "objective": "o", "kind": "research"}
    values[field] = ""
    with pytest.raises(ValueError, match="must not be empty"):
        ResearchProblem(ResearchProblem.Config(**values))


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
