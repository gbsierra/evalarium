"""Plain-data records for one evaluation protocol execution.

An ``Evaluation`` config describes a protocol.  An ``EvaluationRun`` is one
concrete expansion of that protocol across treatments and repetitions.  The
records keep references to per-run receipts; they do not copy native Sagent,
KnowOp, Trackinizer, or PriML data.
"""
# pyright: reportAny=false, reportExplicitAny=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from treekle import from_plain

from evalarium.experimental.gabriel.lib.files import write_json
from evalarium.experimental.gabriel.campaigns.core.evidence.receipts import RunReceipt


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


@dataclass(frozen=True, slots=True, kw_only=True)
class TreatmentRun:
    """One treatment/repetition cell in an evaluation run."""

    evaluation_run_id: str
    run_id: str
    treatment: str
    repetition: int
    status: str
    receipt: RunReceipt | None = field(default=None, repr=False, compare=False)
    receipt_ref: str | None = None
    failure_reason: str | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("evaluation_run_id", self.evaluation_run_id),
            ("run_id", self.run_id),
            ("treatment", self.treatment),
            ("status", self.status),
        ):
            if not value.strip():
                raise ValueError(f"treatment run {name} must not be empty")
        if self.repetition < 1:
            raise ValueError("treatment run repetition must be positive")

    def as_dict(self) -> dict[str, Any]:
        """Return only orchestration identity and receipt references.

        The terminal receipt remains the per-run source of truth.  Keeping its
        path/reference here avoids writing the same receipt into an aggregate
        evaluation record a second time.

        Returns:
          record: Treekle-safe treatment-run fields.

        """
        return {
            "evaluation_run_id": self.evaluation_run_id,
            "run_id": self.run_id,
            "treatment": self.treatment,
            "repetition": self.repetition,
            "status": self.status,
            "receipt_ref": self.receipt_ref,
            "failure_reason": self.failure_reason,
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class EvaluationRun:  # pragma: no cover -- persisted run receipt boundary.
    """Aggregate identity for one concrete evaluation protocol execution."""

    evaluation: str
    run_id: str
    status: str
    treatment_runs: tuple[TreatmentRun, ...] = ()
    config_sha256: str | None = None

    def __post_init__(self) -> None:
        for name, value in (
            ("evaluation", self.evaluation),
            ("run_id", self.run_id),
            ("status", self.status),
        ):
            if not value.strip():
                raise ValueError(f"evaluation run {name} must not be empty")

    @property
    def receipts(self) -> tuple[RunReceipt, ...]:
        """Return completed per-treatment receipts held by this process."""
        return tuple(
            item.receipt for item in self.treatment_runs if item.receipt is not None
        )

    def as_dict(self) -> dict[str, Any]:
        """Return a Treekle-safe aggregate without duplicating receipts.

        Returns:
          record: Treekle-safe evaluation-run fields.

        """
        return {
            "schema": "rekursiv.evaluation_run.v1",
            "evaluation": self.evaluation,
            "run_id": self.run_id,
            "status": self.status,
            "config_sha256": self.config_sha256,
            "treatment_runs": [item.as_dict() for item in self.treatment_runs],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> EvaluationRun:
        """Read an aggregate record without importing executable objects."""
        if data.get("schema") != "rekursiv.evaluation_run.v1":
            raise ValueError("unsupported evaluation run schema")
        cleaned = {key: value for key, value in data.items() if key != "schema"}
        return from_plain(cleaned, cls, allow_imports=False)

    def write(self, destination: str | Path) -> Path:
        """Write the aggregate orchestration record as JSON."""
        return write_json(Path(destination), self.as_dict())


def aggregate_status(runs: Iterable[TreatmentRun]) -> str:
    """Derive an aggregate status without hiding partial failures.

    Args:
      runs: Treatment runs contributing to the aggregate.

    Returns:
      status: Aggregate status preserving failures and incomplete runs.

    """
    items = tuple(runs)
    if not items:
        return "incomplete"
    if all(item.status == "dry_run" for item in items):
        return "dry_run"
    if all(item.status in {"complete", "dry_run"} for item in items):
        return "complete"
    if any(item.status == "failed" for item in items):
        return "failed"
    return "incomplete"


__all__ = ["EvaluationRun", "TreatmentRun", "aggregate_status"]
