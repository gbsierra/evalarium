"""Configgle definition for one complete evaluation."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field
from pathlib import Path

import hashlib

from configgle import Fig, Makeable
from treekle import json_dumps

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
)
from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.evals.core.execution.contracts import (
    Collector,
    Executor,
)
from evalarium.experimental.gabriel.shared.prompts import Prompt
from evalarium.experimental.gabriel.shared.runtime import EvaluationRuntime


def _config_digest(config: Evaluation.Config) -> str:
    """Return the deterministic digest of an evaluation definition."""
    encoded = json_dumps(
        config,
        target=Evaluation.Config,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(encoded.encode()).hexdigest()


class Evaluation:
    """Made evaluation definition composed from campaigns and benchmarks."""

    class Config(Fig["Evaluation"]):
        name: str = ""
        """Receipt id. Launch fills it from the factory path when empty."""
        doc: str = ""
        """Factory docstring. Launch fills it when empty."""

        campaigns: MutableMapping[str, Makeable[Campaign]] = field(
            default_factory=dict[str, Makeable[Campaign]],
        )
        """Named campaigns this evaluation runs."""
        benchmarks: MutableMapping[str, Makeable[Benchmark]] = field(
            default_factory=dict[str, Makeable[Benchmark]],
        )
        """Named benchmarks this evaluation measures."""

        runtime: Makeable[EvaluationRuntime] = field(
            default_factory=EvaluationRuntime.Config
        )
        """Launch settings for KnowOp, Sagent, budget, and Trackinizer."""

        executor: Makeable[Executor] | None = None
        """Sagent backend, or a benchmark runner when the evaluation is benchmark-only."""
        collector: Makeable[Collector] | None = None
        """Collector that turns execution output into the run receipt."""

        prompt: Makeable[Prompt] | None = None
        """Composed session prompt for this evaluation."""
        inputs: tuple[Path, ...] = ()
        """Eval-owned provenance files hashed into the run receipt."""
        skills: tuple[str, ...] = ()
        """Native skill names downloaded and provided to a Sagent session."""
        session_paths: MutableMapping[str, str] = field(
            default_factory=dict[str, str],
        )
        """Session environment names mapped to directories under the run output."""

    def __init__(
        self,
        config: Config,
        *,
        base_config_sha256: str | None = None,
        output_dir: Path | None = None,
    ) -> None:
        # pragma: no mutate[diagnostic-text] start -- Error wording is for people.
        if not config.name.strip():
            raise ValueError("eval name must not be empty")
        # pragma: no mutate end
        # Each evaluation is already a complete, independently reproducible
        # definition. A/B comparison is performed across complete configs.
        self.base_config_sha256 = base_config_sha256 or _config_digest(config)
        self.config = config
        self.resolved_config_sha256 = _config_digest(config)
        self.name = config.name
        self.doc = config.doc
        self.campaigns = {
            key: campaign.make() for key, campaign in config.campaigns.items()
        }
        self.benchmarks = {
            key: benchmark.make() for key, benchmark in config.benchmarks.items()
        }
        if not self.campaigns and not self.benchmarks:
            raise ValueError(
                "eval must compose at least one campaign or benchmark",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.runtime = config.runtime.make()
        self.sagent = self.runtime.sagent
        self.budget = self.runtime.budget
        self.session_paths = dict(config.session_paths)
        self.executor = config.executor.make() if config.executor is not None else None
        self.collector = (
            config.collector.make() if config.collector is not None else None
        )
        self.target = self.runtime.trackinizer.graph
        self.trackinizer_adapter: object | None = None
        self.prompt = config.prompt.make() if config.prompt is not None else None
        self.skills = tuple(config.skills)
        self.output_dir = output_dir

    @property
    def launches_sagent(self) -> bool:
        """Return whether this evaluation starts a Sagent session."""
        if self.executor is not None:
            return self.executor.launches_sagent
        return bool(self.campaigns)


__all__ = ["Evaluation"]
