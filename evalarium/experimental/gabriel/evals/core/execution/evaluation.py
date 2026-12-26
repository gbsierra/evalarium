"""Executable evaluation orchestration."""
# pyright: reportAny=false, reportExplicitAny=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from __future__ import annotations

from collections.abc import MutableMapping, MutableSequence
from dataclasses import field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import hashlib
import inspect
import uuid

from configgle import Fig, Makeable
from treekle import PlainTree, json_dumps

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
)
from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.campaigns.core.execution.adapters.trackinizer.environment import (
    build_trackinizer_adapter,
)
from evalarium.experimental.gabriel.evals.core.definition.integrations import (
    IntegrationBinding,
)
from evalarium.experimental.gabriel.evals.core.evidence.candidates import (
    CandidateManifest,
)
from evalarium.experimental.gabriel.evals.core.execution.benchmark import (
    BenchmarkRunExecutor,
)
from evalarium.experimental.gabriel.evals.core.execution.native_runtime import (
    validate_native_runtimes,
)
from evalarium.experimental.gabriel.evals.core.execution.prepared_run import (
    PreparedRun,
    build_prepared_run,
    render_evaluation_prompt,
)
from evalarium.experimental.gabriel.evals.core.execution.results import (
    ExecutionResult,
)
from evalarium.experimental.gabriel.evals.core.execution.trackinizer_phases import (
    run_trackinizer_phases,
)
from evalarium.experimental.gabriel.shared.prompts import Prompt
from evalarium.experimental.gabriel.shared.runtime import EvaluationRuntime


if TYPE_CHECKING:
    from collections.abc import Mapping

    from evalarium.experimental.gabriel.evals.core.evidence.receipts import (
        RunReceipt,
    )


class Executor(Protocol):
    """Backend that performs one resolved evaluation run."""

    def execute(
        self,
        eval_run: Evaluation,
        *,
        run_id: str,
        prepared_run: PreparedRun | None = None,
    ) -> ExecutionResult:
        """Run one evaluation and return its execution result."""
        ...


class Collector(Protocol):
    """Component that normalizes an execution into the evaluation receipt."""

    def collect(
        self,
        eval_run: Evaluation,
        *,
        execution: ExecutionResult,
        run_id: str,
    ) -> ExecutionResult:
        """Normalize one execution into the result the receipt records."""
        ...


def _merge_results(
    campaign: ExecutionResult,
    benchmark: ExecutionResult,
    *,
    run_id: str,
) -> ExecutionResult:
    """Combine one campaign result and one benchmark result."""
    statuses = (campaign.status, benchmark.status)
    if "failed" in statuses:
        status = "failed"
    elif all(item in {"complete", "completed", "dry_run"} for item in statuses):
        status = "dry_run" if "dry_run" in statuses else "complete"
    else:
        status = "incomplete"
    failure_reason = benchmark.failure_reason or campaign.failure_reason
    return ExecutionResult(
        status=status,
        artifacts={**campaign.artifacts, **benchmark.artifacts},
        metrics={**campaign.metrics, **benchmark.metrics},
        diagnostics={
            "campaign": dict(campaign.diagnostics),
            "benchmark": dict(benchmark.diagnostics),
        },
        failure_reason=failure_reason,
        native_ids={**campaign.native_ids, **benchmark.native_ids},
        native_revisions={**campaign.native_revisions, **benchmark.native_revisions},
        input_digests={**campaign.input_digests, **benchmark.input_digests},
        run_id=run_id,
    )


def config_digest(config: Evaluation.Config) -> str:
    """Return the deterministic digest of an evaluation definition."""
    encoded = json_dumps(
        config,
        target=Evaluation.Config,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(encoded.encode()).hexdigest()


def _finalize_receipt(
    evaluation: Evaluation,
    prepared_run: PreparedRun,
    execution: ExecutionResult,
    *,
    run_id: str,
    output_dir: Path | None,
) -> RunReceipt:
    """Stamp prepared-run provenance onto the collected execution and write the receipt."""
    receipt = execution.to_receipt(
        campaign_id=(
            evaluation.primary_campaign.name
            if evaluation.primary_campaign
            else evaluation.name
        ),
        evaluation_id=evaluation.name,
        run_id=run_id,
    )
    provenance: dict[str, PlainTree] = {
        **receipt.provenance,
        "base_config_sha256": prepared_run.base_config_sha256,
        "resolved_config_sha256": prepared_run.resolved_config_sha256,
    }
    if prepared_run.prompt_sources:
        provenance["prompt_sources"] = list(prepared_run.prompt_sources)
    if prepared_run.prompt_sha256 is not None:
        provenance["prompt_sha256"] = prepared_run.prompt_sha256
    raw_sources = execution.artifacts.get("skill_sources")
    raw_digests = execution.artifacts.get("skill_digests")
    skill_sources = (
        tuple(str(item) for item in raw_sources)
        if isinstance(raw_sources, list)
        else prepared_run.skill_sources
    )
    skill_digests = (
        {str(key): str(value) for key, value in raw_digests.items()}
        if isinstance(raw_digests, dict)
        else prepared_run.skill_digests
    )
    if skill_sources:
        provenance["skill_sources"] = list(skill_sources)
    if skill_digests:
        provenance["skill_digests"] = dict(skill_digests)
    if (
        evaluation.sagent.model_provider is not None
        and evaluation.sagent.model_provider != ""
        and evaluation.sagent.model is not None
        and evaluation.sagent.model != ""
    ):
        provenance["sagent_model"] = (
            f"{evaluation.sagent.model_provider}/{evaluation.sagent.model}"
        )
    final_receipt = replace(
        receipt,
        native_revisions={**prepared_run.native_revisions, **receipt.native_revisions},
        input_digests={**prepared_run.input_digests, **receipt.input_digests},
        provenance=provenance,
    )
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        final_receipt.write(output_dir / f"{run_id}.json")
    return final_receipt


class Evaluation:  # pragma: no cover -- campaign orchestration boundary.
    """Executable evaluation protocol built around Configgle and Treekle.

    An evaluation composes named campaigns and named benchmarks. ``run()``
    executes the pieces the config declared.
    """

    class Config(Fig["Evaluation"]):
        name: str = ""
        """Receipt id. Launch fills it from the factory path when empty."""
        doc: str = ""
        """Factory docstring. Launch fills it when empty."""

        campaigns: MutableMapping[str, Makeable[Campaign]] = field(
            default_factory=dict[str, Makeable[Campaign]],
        )
        benchmarks: MutableMapping[str, Makeable[Benchmark]] = field(
            default_factory=dict[str, Makeable[Benchmark]],
        )

        runtime: Makeable[EvaluationRuntime] = field(
            default_factory=EvaluationRuntime.Config
        )

        # Sagent backend, or a benchmark runner when the evaluation is
        # benchmark-only. Execution supplies the benchmark runner when unset.
        executor: Makeable[Executor] | None = None
        collector: Makeable[Collector] | None = None

        prompt: Makeable[Prompt] | None = None
        inputs: tuple[Path, ...] = ()
        """Eval-owned provenance files hashed into the run receipt."""
        skills: tuple[str, ...] = ()
        """Native skill names downloaded and provided to a Sagent session."""
        trackinizer_phases: tuple[str, ...] = ()
        """Trackinizer phases requested around native execution."""
        trackinizer_adapter_factory: Makeable[object] | None = None
        """Optional Trackinizer adapter. None builds the default adapter."""
        integrations: MutableSequence[Makeable[IntegrationBinding]] = field(
            default_factory=list[Makeable[IntegrationBinding]],
        )
        """Native integrations enabled by this evaluation."""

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
        self.base_config_sha256 = base_config_sha256 or config_digest(config)
        self.config = config
        self.resolved_config_sha256 = config_digest(config)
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
        self.integrations = tuple(item.make() for item in config.integrations)
        self.executor = config.executor.make() if config.executor is not None else None
        self.collector = (
            config.collector.make() if config.collector is not None else None
        )
        self.target = self.runtime.trackinizer.graph
        self.trackinizer_phases = tuple(config.trackinizer_phases)
        self.trackinizer_adapter = self._build_trackinizer_adapter(config)
        self.prompt = config.prompt.make() if config.prompt is not None else None
        self.skills = tuple(config.skills)
        self.output_dir = output_dir

    def _build_trackinizer_adapter(self, config: Config) -> object | None:
        """Build the Trackinizer adapter for a Sagent evaluation."""
        if not self.launches_sagent:
            return None
        if config.trackinizer_adapter_factory is not None:
            return config.trackinizer_adapter_factory.make()
        if self.target is None:
            return None
        return build_trackinizer_adapter(self.runtime.trackinizer, self.target)

    @property
    def primary_campaign(self) -> Campaign | None:
        """Return the first campaign for integrations requiring one target."""
        return next(iter(self.campaigns.values()), None)

    @property
    def launches_sagent(self) -> bool:
        """Return whether this evaluation starts a Sagent session."""
        if self.campaigns:
            return True
        executor = self.executor
        return executor is not None and not isinstance(executor, BenchmarkRunExecutor)

    def render_prompt(self) -> tuple[str, tuple[str, ...], str | None]:
        """Compose the ordered prompt sources and hash them."""
        return render_evaluation_prompt(self.prompt, self.campaigns)

    def prepare_run(
        self,
        *,
        run_id: str,
        native_revisions: Mapping[str, str] | None = None,
        output_dir: Path | None = None,
    ) -> PreparedRun:
        """Build the prepared run shared by Trackinizer phases, integrations, and executor."""
        return build_prepared_run(
            name=self.name,
            campaigns=self.campaigns,
            prompt=self.prompt,
            inputs=self.config.inputs,
            runtime=self.runtime,
            budget=self.budget,
            integrations=self.integrations,
            target=self.target,
            evaluation_output_dir=self.output_dir,
            run_id=run_id,
            native_revisions=native_revisions,
            output_dir=output_dir,
            base_config_sha256=self.base_config_sha256,
            resolved_config_sha256=self.resolved_config_sha256,
        )

    @classmethod
    def validate(
        cls,
        config: Config,
        *,
        output_dir: Path | None = None,
    ) -> PreparedRun:
        """Validate one complete evaluation and prepare its run snapshot."""
        base = config.finalized()
        evaluation = cls(base, output_dir=output_dir)
        return evaluation.prepare_run(run_id=f"validate-{evaluation.name}")

    def run(
        self,
        *,
        run_id: str | None = None,
        output_dir: Path | None = None,
    ) -> RunReceipt:
        """Execute the configured arm and emit a standard receipt.

        Args:
          run_id: The run; generated from the evaluation when not given.
          output_dir: Directory to write the local receipt.

        Returns:
          receipt: The run's local control record, its provenance holding
            config hashes and prompt and skill digests; also written to the
            output directory when one is set.

        """
        if self.launches_sagent and self.executor is None:
            raise ValueError(
                "evaluation.run() requires an executor when it starts Sagent; "
                "use Evaluation.validate() to inspect a configuration without "
                "executing it",
            )
        resolved_run_id = run_id or f"{self.name}-{uuid.uuid4().hex[:8]}"
        native_revisions: dict[str, str] = {}
        if self.runtime.require_native_runtimes and self.runtime.native_runtimes:
            validate_native_runtimes(self.runtime.native_runtimes)
            native_revisions = {
                name: runtime.revision
                for name, runtime in self.runtime.native_runtimes.items()
            }
        effective_output_dir = output_dir or self.output_dir
        prepared_run = self.prepare_run(
            run_id=resolved_run_id,
            native_revisions=native_revisions,
            output_dir=effective_output_dir,
        )
        for integration in self.integrations:
            if integration.preflight_check is not None:
                integration.preflight_check(prepared_run)
        pre = tuple(
            phase
            for phase in self.trackinizer_phases
            if phase in {"preflight", "prepare", "restore"}
        )
        post = tuple(phase for phase in self.trackinizer_phases if phase not in pre)
        evidence_dir = prepared_run.output_dir / "trackinizer"
        trackinizer_evidence = run_trackinizer_phases(
            self.trackinizer_adapter,
            pre,
            evidence_dir=evidence_dir,
        )
        try:
            execution = self._execute_declared(prepared_run)
        finally:
            trackinizer_evidence.update(
                run_trackinizer_phases(
                    self.trackinizer_adapter,
                    post,
                    evidence_dir=evidence_dir,
                ),
            )
        collected_artifacts = trackinizer_evidence.get("collect_artifacts")
        if collected_artifacts is not None:
            execution = replace(
                execution,
                artifacts={
                    **execution.artifacts,
                    **collected_artifacts,
                },
            )
        collected = (
            execution
            if self.collector is None
            else self.collector.collect(
                self,
                execution=execution,
                run_id=resolved_run_id,
            )
        )
        return _finalize_receipt(
            self,
            prepared_run,
            collected,
            run_id=resolved_run_id,
            output_dir=effective_output_dir,
        )

    def _execute_declared(self, prepared_run: PreparedRun) -> ExecutionResult:
        """Run the Sagent session and benchmarks declared on this evaluation."""
        session_result: ExecutionResult | None = None
        if self.launches_sagent:
            session_result = self._execute_session(prepared_run)
            if self.benchmarks and session_result.status not in {
                "complete",
                "completed",
                "dry_run",
            }:
                return session_result
        if not self.benchmarks:
            if session_result is None:
                raise ValueError(
                    "eval must compose at least one campaign or benchmark",
                )
            return session_result
        candidate: dict[str, PlainTree] = {}
        if session_result is not None:
            candidate["candidate_manifest"] = CandidateManifest.from_execution(
                evaluation_id=self.name,
                campaign=(
                    self.primary_campaign.name
                    if self.primary_campaign is not None
                    else self.name
                ),
                run_id=session_result.run_id or prepared_run.run_id,
                execution=session_result,
            ).as_dict()
        benchmark_executor = self._benchmark_executor()
        if session_result is not None and session_result.status == "dry_run":
            benchmark_result = ExecutionResult(
                status="dry_run",
                diagnostics={
                    "note": "benchmark execution skipped after a dry-run session",
                },
                run_id=prepared_run.run_id,
            )
        else:
            benchmark_result = benchmark_executor.execute(
                self,
                run_id=prepared_run.run_id,
                prepared_run=prepared_run,
                candidate=candidate,
            )
        if session_result is None:
            return benchmark_result
        return _merge_results(
            session_result,
            benchmark_result,
            run_id=prepared_run.run_id,
        )

    def _execute_session(self, prepared_run: PreparedRun) -> ExecutionResult:
        """Run the injected Sagent backend."""
        executor = self.executor
        if executor is None:
            raise ValueError("evaluation that starts Sagent requires an executor")
        if "prepared_run" in inspect.signature(executor.execute).parameters:
            return executor.execute(
                self, run_id=prepared_run.run_id, prepared_run=prepared_run
            )
        return executor.execute(self, run_id=prepared_run.run_id)

    def _benchmark_executor(self) -> BenchmarkRunExecutor:
        """Return the injected benchmark runner, or the default runner."""
        if isinstance(self.executor, BenchmarkRunExecutor):
            return self.executor
        return BenchmarkRunExecutor.Config().make()


__all__ = [
    "Collector",
    "Evaluation",
    "Executor",
    "config_digest",
]
