"""Executable evaluation orchestration."""
# pyright: reportAny=false, reportExplicitAny=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import hashlib
import inspect
import uuid

from configgle import Fig
from treekle import PlainTree, json_dumps

from evalarium.experimental.gabriel.campaigns.core.execution.inputs import (
    declared_input_paths,
)
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.lifecycle import (
    run_target_phases,
)
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.native_runtime import (
    validate_native_runtimes,
)
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.results import (
    ExecutionResult,
)
from evalarium.experimental.gabriel.evals.core.definition.evaluation import (
    Evaluation as EvaluationDefinition,
)
from evalarium.experimental.gabriel.evals.core.evidence.candidates import (
    CandidateManifest,
)
from evalarium.experimental.gabriel.evals.core.evidence.runs import (
    EvaluationExecution,
    EvaluationRun,
    aggregate_status,
)
from evalarium.experimental.gabriel.evals.core.execution.benchmark import (
    BenchmarkRunExecutor,
)
from evalarium.experimental.gabriel.evals.core.execution.plan import ExecutionPlan
from evalarium.experimental.gabriel.lib.files import sha256
from evalarium.experimental.gabriel.shared.prompts import (
    render_prompts,
)


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from evalarium.experimental.gabriel.campaigns.core.definition.campaign import (
        Campaign,
    )
    from evalarium.experimental.gabriel.campaigns.core.evidence.receipts import (
        RunReceipt,
    )
    from evalarium.experimental.gabriel.shared.runtime import (
        TrackinizerGraph,
    )


class NoOpExecutor:
    """Test executor that returns a configured result without native work."""

    class Config(Fig["NoOpExecutor"]):
        status: str = "complete"
        """Status written to the emitted ExecutionResult."""

        note: str = "No native work submitted."
        """Diagnostic message recorded on the result."""

    def __init__(self, config: Config) -> None:
        self.status = config.status
        self.note = config.note

    def execute(
        self,
        eval_run: Evaluation,
        *,
        run_id: str,
        plan: ExecutionPlan | None = None,
    ) -> ExecutionResult:
        """Return a configured result without invoking native tools.

        Args:
          eval_run: The evaluation.
          run_id: The run.
          plan: Unused.

        Returns:
          result: The configured status and note.

        """
        del plan
        return ExecutionResult(
            status=self.status,
            diagnostics={"note": self.note, "evaluation": eval_run.name},
            run_id=run_id,
        )


class PassthroughCollector:
    """Default collector that leaves ExecutionResult unchanged."""

    class Config(Fig["PassthroughCollector"]):
        pass

    def __init__(self, config: Config) -> None:
        del config

    def collect(
        self,
        eval_run: Evaluation,
        *,
        execution: ExecutionResult,
        run_id: str,
    ) -> ExecutionResult:
        """Return the execution unchanged.

        Args:
          eval_run: Unused.
          execution: The executor's result.
          run_id: Unused.

        Returns:
          result: ``execution``.

        """
        del eval_run, run_id
        return execution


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


def config_digest(config: EvaluationDefinition.Config) -> str:
    """Return the deterministic digest of an evaluation definition."""
    encoded = json_dumps(
        config,
        target=EvaluationDefinition.Config,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(encoded.encode()).hexdigest()


class Evaluation:  # pragma: no cover -- campaign orchestration boundary.
    """Executable evaluation protocol built around Configgle and Treekle.

    An evaluation composes named campaigns and named benchmarks. ``run()``
    executes the pieces the config declared.
    """

    # The Configgle definition lives in ``core.definition``.  Keeping this
    # alias preserves the established ``Evaluation.Config`` API while keeping
    # execution behavior in this module.
    Config = EvaluationDefinition.Config

    def __init__(
        self,
        config: Config,
        *,
        base_config_sha256: str | None = None,
        output_dir: Path | None = None,
    ) -> None:
        # pragma: no mutate[diagnostic-text] start -- Error wording is for people.
        if not config.name.strip() or not config.objective.strip():
            raise ValueError("eval name and objective must not be empty")
        # pragma: no mutate end
        # Each evaluation is already a complete, independently reproducible
        # definition. A/B comparison is performed across complete configs.
        self.base_config_sha256 = base_config_sha256 or config_digest(config)
        self.config = config
        self.resolved_config_sha256 = config_digest(config)
        self.name = config.name
        self.objective = config.objective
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
        self.candidate = dict(config.candidate)
        self.integrations = tuple(item.make() for item in config.integrations)
        self.executor = config.executor.make() if config.executor is not None else None
        self.collector = (
            config.collector.make()
            if config.collector is not None
            else PassthroughCollector.Config().make()
        )
        self.target = self.runtime.target
        session_executor = self.executor if self.launches_sagent else None
        lifecycle_for = getattr(session_executor, "lifecycle_for", None)
        self.lifecycle = lifecycle_for(self) if callable(lifecycle_for) else None
        self.lifecycle_phases = tuple(
            getattr(session_executor, "lifecycle_phases", ()),
        )
        self.prompt = config.prompt.make() if config.prompt is not None else None
        self.output_dir = output_dir

    @classmethod
    def config_digest(cls, config: Evaluation.Config) -> str:
        """Return the canonical digest of an evaluation configuration."""
        return config_digest(config)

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

    @property
    def selected_target(self) -> TrackinizerGraph | None:
        """The Trackinizer target owned by this evaluation, if any."""
        return self.target

    def render_prompt(self) -> tuple[str, tuple[str, ...], str | None]:
        """Compose the ordered prompt sources and hash them.

        The evaluation prompt is the complete rendered prompt when it is set.
        Campaign prompts are used only when the evaluation declares none. A
        missing file is skipped.

        Returns:
          rendered: The composed prompt.
          sources: The files it came from.
          digest: Its SHA-256 digest, or ``None`` when empty.

        """
        if self.prompt is not None:
            rendered, sources = render_prompts(self.prompt)
        else:
            rendered, sources = render_prompts(
                *(campaign.prompt for campaign in self.campaigns.values()),
            )
        if not rendered:
            return "", (), None
        return (
            rendered,
            tuple(str(path) for path in sources),
            hashlib.sha256(rendered.encode()).hexdigest(),
        )

    def compute_input_digests(self) -> dict[str, str]:
        """Hash readable campaign and evaluation provenance files.

        Returns:
          digests: Each readable input's SHA-256 digest, by file name.

        Missing or unreadable paths are omitted to preserve the existing
        prompt-contract behavior. Required-resource enforcement belongs to the
        native runtime that owns that resource, not to this path collector.

        """
        paths = list(self.config.inputs)
        for campaign in self.campaigns.values():
            paths.extend(declared_input_paths(campaign.input_manifest))
        digests: dict[str, str] = {}
        for path in dict.fromkeys(paths):
            if not path.is_file():
                continue
            try:
                digests[path.name] = sha256(path)
            except OSError:
                continue
        return digests

    def declared_skill_paths(self) -> tuple[Path, ...]:
        """Return campaign skill files, deduplicated.

        Returns:
          paths: The skill files, in declaration order.

        """
        paths: list[Path] = []
        for campaign in self.campaigns.values():
            paths.extend(campaign.skills)
        return tuple(dict.fromkeys(paths))

    def compute_skill_digests(self) -> dict[str, str]:
        """Hash the declared skills that exist, without loading them into the prompt.

        Returns:
          digests: Each skill's SHA-256 digest, by path.

        """
        return {
            str(path): sha256(path)
            for path in self.declared_skill_paths()
            if path.is_file()
        }

    def prepare_plan(
        self,
        *,
        run_id: str,
        native_revisions: Mapping[str, str] | None = None,
        output_dir: Path | None = None,
    ) -> ExecutionPlan:
        """Build the plan shared by the lifecycle, integrations, and executor.

        Args:
          run_id: The run.
          native_revisions: The pinned native checkouts' revisions.
          output_dir: Directory for this run's plan outputs.

        Returns:
          plan: The rendered prompt, digests, environments, and limits; each
            integration may add session variables.

        """
        rendered_prompt, prompt_sources, prompt_sha256 = self.render_prompt()
        try:
            launcher_env = self.runtime.local_launcher_environment()
        except ValueError:
            launcher_env = dict(self.runtime.launcher_environment)
        plan = ExecutionPlan(
            campaigns=self.campaigns,
            run_id=run_id,
            output_dir=(output_dir or self.output_dir or Path(".runs"))
            / self.name
            / self.name
            / run_id,
            rendered_prompt=rendered_prompt,
            prompt_sources=prompt_sources,
            prompt_sha256=prompt_sha256,
            skill_sources=tuple(str(path) for path in self.declared_skill_paths()),
            skill_digests=self.compute_skill_digests(),
            launcher_env=launcher_env,
            session_env=dict(self.runtime.knowop.session_environment),
            timeout_seconds=self.budget.session_limit(),
            native_revisions=dict(native_revisions or {}),
            native_runtimes=dict(self.runtime.native_runtimes),
            selected_target=self.selected_target,
            input_digests=self.compute_input_digests(),
            candidate=self.candidate,
            integrations={
                integration.name: dict(integration.settings)
                for integration in self.integrations
            },
            base_config_sha256=self.base_config_sha256,
            resolved_config_sha256=self.resolved_config_sha256,
        )
        session_env = dict(plan.session_env)
        for integration in self.integrations:
            if integration.session_env_builder is not None:
                session_env.update(integration.session_env_builder(plan))
        return replace(plan, session_env=session_env)

    @classmethod
    def validate(
        cls,
        config: Config,
        *,
        output_dir: Path | None = None,
    ) -> ExecutionPlan:
        """Validate one complete evaluation and prepare its plan."""
        base = config.finalized()
        evaluation = cls(base, output_dir=output_dir)
        return evaluation.prepare_plan(run_id=f"validate-{evaluation.name}")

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
        plan = self.prepare_plan(
            run_id=resolved_run_id,
            native_revisions=native_revisions,
            output_dir=effective_output_dir,
        )
        for integration in self.integrations:
            if integration.preflight_check is not None:
                integration.preflight_check(plan)
        pre = tuple(
            phase
            for phase in self.lifecycle_phases
            if phase in {"preflight", "prepare", "restore"}
        )
        post = tuple(phase for phase in self.lifecycle_phases if phase not in pre)
        evidence_dir = plan.output_dir / "lifecycle"
        lifecycle = run_target_phases(self.lifecycle, pre, evidence_dir=evidence_dir)
        try:
            execution = self._execute_declared(plan)
        finally:
            lifecycle.update(
                run_target_phases(self.lifecycle, post, evidence_dir=evidence_dir),
            )
        collected_artifacts = lifecycle.get("collect_artifacts")
        if collected_artifacts is not None:
            execution = replace(
                execution,
                artifacts={
                    **execution.artifacts,
                    **collected_artifacts,
                },
            )
        receipt = self.collector.collect(
            self,
            execution=execution,
            run_id=resolved_run_id,
        ).to_receipt(
            campaign_id=(
                self.primary_campaign.name if self.primary_campaign else self.name
            ),
            evaluation_id=self.name,
            run_id=resolved_run_id,
        )
        provenance: dict[str, PlainTree] = {
            **receipt.provenance,
            "base_config_sha256": plan.base_config_sha256,
            "resolved_config_sha256": plan.resolved_config_sha256,
        }
        if plan.prompt_sources:
            provenance["prompt_sources"] = list(plan.prompt_sources)
        if plan.prompt_sha256 is not None:
            provenance["prompt_sha256"] = plan.prompt_sha256
        if plan.skill_sources:
            provenance["skill_sources"] = list(plan.skill_sources)
        if plan.skill_digests:
            provenance["skill_digests"] = dict(plan.skill_digests)
        if (
            self.sagent.model_provider is not None
            and self.sagent.model_provider != ""
            and self.sagent.model is not None
            and self.sagent.model != ""
        ):
            provenance["sagent_model"] = (
                f"{self.sagent.model_provider}/{self.sagent.model}"
            )
        final_receipt = replace(
            receipt,
            native_revisions={**plan.native_revisions, **receipt.native_revisions},
            input_digests={**plan.input_digests, **receipt.input_digests},
            provenance=provenance,
        )
        if effective_output_dir is not None:
            effective_output_dir.mkdir(parents=True, exist_ok=True)
            final_receipt.write(effective_output_dir / f"{resolved_run_id}.json")
        return final_receipt

    def _execute_declared(self, plan: ExecutionPlan) -> ExecutionResult:
        """Run the Sagent session and benchmarks declared on this evaluation."""
        session_result: ExecutionResult | None = None
        if self.launches_sagent:
            session_result = self._execute_session(plan)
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
        candidate = dict(self.candidate)
        if session_result is not None:
            candidate["candidate_manifest"] = CandidateManifest.from_execution(
                evaluation_id=self.name,
                campaign=(
                    self.primary_campaign.name
                    if self.primary_campaign is not None
                    else self.name
                ),
                run_id=session_result.run_id or plan.run_id,
                execution=session_result,
            ).as_dict()
        benchmark_executor = self._benchmark_executor()
        if session_result is not None and session_result.status == "dry_run":
            benchmark_result = ExecutionResult(
                status="dry_run",
                diagnostics={
                    "note": "benchmark execution skipped after a dry-run session",
                },
                run_id=plan.run_id,
            )
        else:
            benchmark_result = benchmark_executor.execute(
                self,
                run_id=plan.run_id,
                plan=plan,
                candidate=candidate,
            )
        if session_result is None:
            return benchmark_result
        return _merge_results(
            session_result,
            benchmark_result,
            run_id=plan.run_id,
        )

    def _execute_session(self, plan: ExecutionPlan) -> ExecutionResult:
        """Run the injected Sagent backend."""
        executor = self.executor
        if executor is None:
            raise ValueError("evaluation that starts Sagent requires an executor")
        if "plan" in inspect.signature(executor.execute).parameters:
            return executor.execute(self, run_id=plan.run_id, plan=plan)
        return executor.execute(self, run_id=plan.run_id)

    def _benchmark_executor(self) -> BenchmarkRunExecutor:
        """Return the injected benchmark runner, or the default runner."""
        if isinstance(self.executor, BenchmarkRunExecutor):
            return self.executor
        return BenchmarkRunExecutor.Config().make()


class EvaluationRunner:
    """Execute complete evaluations and aggregate their independent receipts.

    A/B comparison is represented by ordinary experiment comparison: callers
    provide one complete config per evaluation. This runner only sequences
    those configs and repetitions; it does not synthesize hidden arms.
    """

    @classmethod
    def run(
        cls,
        configs: Sequence[Evaluation.Config],
        *,
        run_id_prefix: str = "evaluation",
        repetitions: int = 1,
        output_dir: Path | None = None,
    ) -> EvaluationRun:
        """Execute each complete config and return one aggregate result.

        Args:
          configs: Complete evaluation configs to run.
          run_id_prefix: Prefix for each child run id.
          repetitions: How many times to run each config.
          output_dir: Directory for receipts; omitted writes nothing.

        Returns:
          result: The aggregate orchestration record.

        """
        if repetitions < 1:
            raise ValueError(
                "repetitions must be positive",  # pragma: no mutate[diagnostic-text] -- Wording is for people.
            )
        resolved = tuple(config.finalized() for config in configs)
        names = tuple(config.name for config in resolved)
        if len(set(names)) != len(names):
            raise ValueError(
                "evaluation names must be unique",  # pragma: no mutate[diagnostic-text] -- Wording is for people.
            )
        executions: list[EvaluationExecution] = []
        for config in resolved:
            evaluation = Evaluation(config, output_dir=output_dir)
            for repetition in range(1, repetitions + 1):
                child_run_id = f"{run_id_prefix}-{evaluation.name}-r{repetition}"
                receipt_ref = (
                    str(output_dir / f"{child_run_id}.json")
                    if output_dir is not None
                    else None
                )
                try:
                    receipt = evaluation.run(run_id=child_run_id)
                except Exception as error:  # noqa: BLE001 -- Preserve partial batch state.
                    executions.append(
                        EvaluationExecution(
                            evaluation_run_id=run_id_prefix,
                            run_id=child_run_id,
                            evaluation=evaluation.name,
                            repetition=repetition,
                            status="failed",
                            receipt_ref=receipt_ref,
                            failure_reason=str(error),
                        ),
                    )
                else:
                    executions.append(
                        EvaluationExecution(
                            evaluation_run_id=run_id_prefix,
                            run_id=child_run_id,
                            evaluation=evaluation.name,
                            repetition=repetition,
                            status=receipt.status,
                            receipt=receipt,
                            receipt_ref=receipt_ref,
                            failure_reason=receipt.failure_reason,
                        ),
                    )
        result = EvaluationRun(
            evaluation=run_id_prefix,
            run_id=run_id_prefix,
            status=aggregate_status(executions),
            executions=tuple(executions),
        )
        if output_dir is not None:
            output_dir.mkdir(parents=True, exist_ok=True)
            result.write(output_dir / f"{run_id_prefix}.evaluation.json")
        return result


__all__ = [
    "Evaluation",
    "EvaluationRunner",
    "NoOpExecutor",
    "PassthroughCollector",
    "config_digest",
]
