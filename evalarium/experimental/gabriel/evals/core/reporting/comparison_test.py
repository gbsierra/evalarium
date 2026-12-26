from __future__ import annotations

import math

from evalarium.experimental.gabriel.evals.core.evidence.receipts import RunReceipt
from evalarium.experimental.gabriel.evals.core.reporting.comparison import (
    build_comparison,
)


def _receipt(evaluation: str, score: float) -> RunReceipt:
    return RunReceipt(
        campaign_id="c",
        run_id=f"{evaluation}-{score}",
        status="complete",
        eval_id=evaluation,
        metrics={"score": score},
    )


def test_scalar_comparison_requires_an_explicit_metric_policy() -> None:
    report = build_comparison(
        [_receipt("a", 1.0), _receipt("a", 3.0), _receipt("b", 5.0)],
        metric="score",
        higher_is_better=True,
        evaluations=("a", "b"),
    )

    assert report.rows == (("a", 2.0, 2), ("b", 5.0, 1))
    assert report.winner == "b"


def test_scalar_comparison_can_use_lower_is_better() -> None:
    report = build_comparison(
        [_receipt("a", 1.0), _receipt("b", 2.0)],
        metric="score",
        higher_is_better=False,
        evaluations=("a", "b"),
    )

    assert report.winner == "a"


def test_non_finite_values_are_not_observations() -> None:
    report = build_comparison(
        [_receipt("a", math.inf), _receipt("b", 2.0)],
        metric="score",
        higher_is_better=True,
        evaluations=("a", "b"),
    )

    assert report.rows == (("b", 2.0, 1),)
    assert report.complete is False


def test_omitted_evaluations_use_receipt_names() -> None:
    report = build_comparison(
        [_receipt("a", 1.0), _receipt("b", 2.0)],
        metric="score",
        higher_is_better=True,
    )

    assert report.evaluation == "a vs b"
    assert report.winner == "b"
