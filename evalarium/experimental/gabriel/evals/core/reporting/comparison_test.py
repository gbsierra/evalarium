from __future__ import annotations

from dataclasses import dataclass

import math

from evalarium.experimental.gabriel.campaigns.core.evidence.receipts import RunReceipt
from evalarium.experimental.gabriel.evals.core.reporting.comparison import (
    build_comparison,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class _Arm:
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class _Evaluation:
    name: str = "eval"
    treatments: tuple[_Arm, ...] = (_Arm(name="a"), _Arm(name="b"))


def _receipt(treatment: str, score: object) -> RunReceipt:
    return RunReceipt(
        campaign_id="c",
        run_id=f"{treatment}-{score}",
        status="complete",
        treatment=treatment,
        metrics={"score": score},  # type: ignore[dict-item]
    )


def test_scalar_comparison_requires_an_explicit_metric_policy() -> None:
    report = build_comparison(
        _Evaluation(),
        [_receipt("a", 1.0), _receipt("a", 3.0), _receipt("b", 5.0)],
        metric="score",
        higher_is_better=True,
    )

    assert report.rows == (("a", 2.0, 2), ("b", 5.0, 1))
    assert report.winner == "b"


def test_scalar_comparison_can_use_lower_is_better() -> None:
    report = build_comparison(
        _Evaluation(),
        [_receipt("a", 1.0), _receipt("b", 2.0)],
        metric="score",
        higher_is_better=False,
    )

    assert report.winner == "a"


def test_non_finite_values_are_not_observations() -> None:
    report = build_comparison(
        _Evaluation(),
        [_receipt("a", math.inf), _receipt("b", 2.0)],
        metric="score",
        higher_is_better=True,
    )

    assert report.rows == (("b", 2.0, 1),)
    assert report.complete is False
