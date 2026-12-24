"""Executable evaluation orchestration."""
# pyright: reportAny=false, reportExplicitAny=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from dataclasses import field, replace
from pathlib import Path
from typing import TYPE_CHECKING

import hashlib
import inspect
import uuid

from configgle import Fig, Makeable
from treekle import PlainTree, from_plain, to_plain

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
    config_digest,
)
from evalarium.experimental.gabriel.evals.core.evidence.candidates import (
    CandidateManifest,
)
from evalarium.experimental.gabriel.evals.core.evidence.runs import (
    EvaluationExecution,
    EvaluationRun,
    aggregate_status,
)
from evalarium.experimental.gabriel.evals.core.execution.contracts import (
    CandidateExecutorProtocol,
    CollectorProtocol,
    ExecutorProtocol,
)
from evalarium.experimental.gabriel.evals.core.execution.plan import ExecutionPlan
from evalarium.experimental.gabriel.lib.files import sha256


if TYPE_CHECKING:
    from evalarium.experimental.gabriel.campaigns.core.definition.campaign import (
        Campaign,
    )
    from evalarium.experimental.gabriel.campaigns.core.definition.prompts import (
        Prompt,
    )
    from evalarium.experimental.gabriel.campaigns.core.evidence.receipts import (
        RunReceipt,
    )
    from evalarium.experimental.gabriel.shared.runtime import (
        TrackinizerTarget,
    )


def _prompt_parts(prompt: Prompt | None) -> list[tuple[Path, str]]:
    """Return one prompt value in the renderer's common source format."""
    if prompt is None:
        return []
    return [(block.path, block.separator_before) for block in prompt.blocks]


class NoOpExecutor:
    """Default dry-run executor returning a skipped ExecutionResult."""

    class Config(Fig["NoOpExecutor"]):
        status: str = "dry_run"
        """Status written to the emitted ExecutionResult."""

        note: str = "No executor injected; dry-run only."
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
        """Return a dry-run result without invoking native tools.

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


class CampaignBenchmarkPipelineExecutor:
    """Sequence an independent campaign executor and benchmark executor.

    This is the evaluation-owned composition boundary. Campaign adapters still
    own swarm/native execution, benchmark adapters still own panel execution
    and scoring, and this class only transfers the campaign result between
    them and merges their normalized receipts.
    """

    class Config(Fig["CampaignBenchmarkPipelineExecutor"]):
        campaigns: MutableMapping[str, Makeable[ExecutorProtocol]] = field(
            default_factory=dict[str, Makeable[ExecutorProtocol]],
        )
        """Named campaign executors, run in insertion or declared order."""

        benchmarks: MutableMapping[str, Makeable[ExecutorProtocol]] = field(
            default_factory=dict[str, Makeable[ExecutorProtocol]],
        )
        """Named benchmark executors, run after the campaign stages."""

        campaign_order: tuple[str, ...] = ()
        """Optional explicit order for campaign names."""

        benchmark_order: tuple[str, ...] = ()
        """Optional explicit order for benchmark names."""

        run_benchmark_after_campaign_failure: bool = False
        """Whether the benchmark should run after a failed campaign stage."""

    def __init__(self, config: Config) -> None:
        if not config.campaigns or not config.benchmarks:
            raise ValueError(
                "campaign-benchmark pipeline requires campaigns and benchmarks",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.campaigns = {
            name: executor.make() for name, executor in config.campaigns.items()
        }
        self.benchmarks = {
            name: executor.make() for name, executor in config.benchmarks.items()
        }
        self.campaign_order = config.campaign_order or tuple(self.campaigns)
        self.benchmark_order = config.benchmark_order or tuple(self.benchmarks)
        unknown_campaigns = set(self.campaign_order) - set(self.campaigns)
        unknown_benchmarks = set(self.benchmark_order) - set(self.benchmarks)
        if unknown_campaigns or unknown_benchmarks:
            raise ValueError("pipeline order names must refer to configured stages")
        self.run_benchmark_after_campaign_failure = (
            config.run_benchmark_after_campaign_failure
        )

    def execute(
        self,
        eval_run: Evaluation,
        *,
        run_id: str,
        plan: ExecutionPlan | None = None,
    ) -> ExecutionResult:
        """Run the campaign, then the benchmark against its candidate.

        Args:
          eval_run: The evaluation.
          run_id: The run.
          plan: The prepared plan; prepared here when not given.

        Returns:
          result: All stage outputs, keyed by campaign or benchmark name.

        """
        resolved_plan = plan or eval_run.prepare_plan(run_id=run_id)
        campaign_results: dict[str, ExecutionResult] = {}
        for name in self.campaign_order:
            result = self.campaigns[name].execute(
                eval_run,
                run_id=run_id,
                plan=resolved_plan,
            )
            campaign_results[name] = result
            if (
                result.status not in {"complete", "dry_run"}
                and not self.run_benchmark_after_campaign_failure
            ):
                return _merge_stage_results(
                    campaign_results=campaign_results,
                    benchmark_results={},
                    run_id=run_id,
                    status=result.status,
                    failure_reason=result.failure_reason,
                )

        final_campaign_name = self.campaign_order[-1]
        candidate_manifests = {
            name: CandidateManifest.from_execution(
                evaluation_id=eval_run.name,
                campaign=name,
                run_id=result.run_id or run_id,
                execution=result,
            ).as_dict()
            for name, result in campaign_results.items()
        }
        candidate = {
            "candidate_manifests": candidate_manifests,
            "candidate_manifest": candidate_manifests[final_campaign_name],
        }
        benchmark_results: dict[str, ExecutionResult] = {}
        for name in self.benchmark_order:
            executor = self.benchmarks[name]
            benchmark_results[name] = (
                executor.execute_with_candidate(
                    eval_run,
                    run_id=run_id,
                    plan=resolved_plan,
                    candidate=candidate,
                )
                if isinstance(executor, CandidateExecutorProtocol)
                else executor.execute(eval_run, run_id=run_id, plan=resolved_plan)
            )
        all_results = (*campaign_results.values(), *benchmark_results.values())
        status = (
            "failed"
            if any(result.status == "failed" for result in all_results)
            else (
                "complete"
                if all(
                    result.status in {"complete", "dry_run"}
                    for result in all_results
                )
                else "incomplete"
            )
        )
        failure_reason = next(
            (
                result.failure_reason
                for result in reversed(all_results)
                if result.failure_reason
            ),
            None,
        )
        return ExecutionResult(
            status=status,
            artifacts=_stage_values(campaign_results, benchmark_results, "artifacts"),
            metrics=_stage_values(campaign_results, benchmark_results, "metrics"),
            diagnostics=_stage_values(
                campaign_results,
                benchmark_results,
                "diagnostics",
            ),
            failure_reason=failure_reason,
            native_ids=_stage_values(campaign_results, benchmark_results, "native_ids"),
            native_revisions=_stage_values(
                campaign_results,
                benchmark_results,
                "native_revisions",
            ),
            input_digests={
                name: digest
                for result in all_results
                for name, digest in result.input_digests.items()
            },
            run_id=run_id,
        )


def _stage_values(
    campaigns: Mapping[str, ExecutionResult],
    benchmarks: Mapping[str, ExecutionResult],
    attribute: str,
) -> dict[str, PlainTree]:
    """Group one result field by campaign and benchmark stage name."""
    return {
        "campaigns": {
            name: dict(getattr(result, attribute))
            for name, result in campaigns.items()
        },
        "benchmarks": {
            name: dict(getattr(result, attribute))
            for name, result in benchmarks.items()
        },
    }


def _merge_stage_results(
    *,
    campaign_results: Mapping[str, ExecutionResult],
    benchmark_results: Mapping[str, ExecutionResult],
    run_id: str,
    status: str,
    failure_reason: str | None,
) -> ExecutionResult:
    """Build a partial result when a campaign stage stops the pipeline."""
    all_results = (*campaign_results.values(), *benchmark_results.values())
    return ExecutionResult(
        status=status,
        artifacts=_stage_values(campaign_results, benchmark_results, "artifacts"),
        metrics=_stage_values(campaign_results, benchmark_results, "metrics"),
        diagnostics=_stage_values(campaign_results, benchmark_results, "diagnostics"),
        failure_reason=failure_reason,
        native_ids=_stage_values(campaign_results, benchmark_results, "native_ids"),
        native_revisions=_stage_values(
            campaign_results,
            benchmark_results,
            "native_revisions",
        ),
        input_digests={
            name: digest
            for result in all_results
            for name, digest in result.input_digests.items()
        },
        run_id=run_id,
    )


class Evaluation:  # pragma: no cover -- campaign orchestration boundary.
    """Executable evaluation protocol built around Configgle & Treekle.

    An evaluation composes named campaigns and named benchmarks. Campaign- and
    benchmark-specific execution remains available through injected executors;
    the evaluation itself is the composition boundary.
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
        self.budget = config.budget.make()
        self.candidate = dict(config.candidate)
        self.integrations = tuple(item.make() for item in config.integrations)
        self.executor = config.executor.make() if config.executor is not None else None
        self.collector = (
            config.collector.make()
            if config.collector is not None
            else PassthroughCollector.Config().make()
        )
        self.target_name = config.target_name
        lifecycle_for = getattr(self.executor, "lifecycle_for", None)
        self.lifecycle = lifecycle_for(self) if callable(lifecycle_for) else None
        self.lifecycle_phases = tuple(
            getattr(self.executor, "lifecycle_phases", ())
        )
        self.prompt = config.prompt.make() if config.prompt is not None else None
        self.output_dir = output_dir
        if (
            self.target_name is not None
            and self.runtime.targets
            and self.target_name not in self.runtime.targets
        ):
            raise ValueError(
                f"evaluation {self.name!r} selects unknown target "
                f"{self.target_name!r}",
            )

    @classmethod
    def config_digest(cls, config: Evaluation.Config) -> str:
        """Return the canonical digest of an evaluation configuration."""
        return config_digest(config)


    @property
    def primary_campaign(self) -> Campaign | None:
        """Return the first campaign for integrations requiring one target."""
        return next(iter(self.campaigns.values()), None)

    @property
    def selected_target(self) -> TrackinizerTarget | None:
        """The Trackinizer target selected by this evaluation, if any."""
        if self.target_name is None:
            return None
        return self.runtime.targets.get(self.target_name)

    def render_prompt(self) -> tuple[str, tuple[str, ...], str | None]:
        """Compose the ordered prompt sources and hash them.

        The campaign prompt comes first, then the evaluation prompt; a missing
        file is skipped.

        Returns:
          rendered: The composed prompt.
          sources: The files it came from.
          digest: Its SHA-256 digest, or ``None`` when empty.

        """
        parts: list[tuple[Path, str]] = []
        for campaign in self.campaigns.values():
            parts.extend(_prompt_parts(campaign.prompt))
        if self.prompt is not None:
            parts.extend(_prompt_parts(self.prompt))
        chunks: list[str] = []
        sources: list[str] = []
        for path, separator in parts:
            if path.is_file():
                text = path.read_bytes().decode()
                chunks.append(separator + text if chunks else text)
                sources.append(str(path))
        if not chunks:
            return "", (), None
        rendered = "".join(chunks)
        return rendered, tuple(sources), hashlib.sha256(rendered.encode()).hexdigest()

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
            paths.extend(campaign.declared_input_paths())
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

        Returns:
          plan: The rendered prompt, digests, environments, and limits; each
            integration may add session variables.

        """
        rendered_prompt, prompt_sources, prompt_sha256 = self.render_prompt()
        try:
            launcher_env = self.runtime.local_launcher_environment()
        except ValueError:
            launcher_env = dict(self.runtime.config.launcher_environment)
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
            session_env=dict(self.runtime.knowop.config.session_environment),
            timeout_seconds=self.budget.bounded_duration(
                self.runtime.values.get("time_limit"),
            ),
            native_revisions=dict(native_revisions or {}),
            native_runtimes=dict(self.runtime.native_runtimes),
            runtime_values=dict(self.runtime.values),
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

        Returns:
          receipt: The run's outcome, its provenance holding the config,
            prompt and skill digests, and lifecycle evidence; also written to
            the output directory when one is set.

        """
        if self.executor is None:
            raise ValueError(
                "evaluation.run() requires an executor; use Evaluation.validate() "
                "to inspect a configuration without executing it",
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
            if "plan" in inspect.signature(self.executor.execute).parameters:
                execution = self.executor.execute(self, run_id=plan.run_id, plan=plan)
            else:
                execution = self.executor.execute(self, run_id=plan.run_id)
        finally:
            lifecycle.update(
                run_target_phases(self.lifecycle, post, evidence_dir=evidence_dir),
            )
        collected_artifacts = lifecycle.get("collect_artifacts")
        if collected_artifacts:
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
            campaign_id=(self.primary_campaign.name if self.primary_campaign else self.name),
            evaluation_id=self.name,
            run_id=resolved_run_id,
        )
        provenance: dict[str, PlainTree] = {
            **receipt.provenance,
            "config": from_plain(to_plain(self.config), dict[str, PlainTree]),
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
        if lifecycle:
            provenance["lifecycle"] = dict(lifecycle)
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


class EvaluationRunner:
    """Execute complete evaluations and aggregate their independent receipts.

    A/B comparison is represented by ordinary experiment comparison: callers
    provide one complete config per evaluation. This runner only sequences
    those configs and repetitions; it does not synthesize hidden arms.
    """

    @classmethod
    def run(
        cls,
        configs: Sequence[Makeable[Evaluation.Config]],
        *,
        run_id_prefix: str = "evaluation",
        repetitions: int = 1,
        output_dir: Path | None = None,
    ) -> EvaluationRun:
        """Execute each complete config and return one aggregate result."""
        if repetitions < 1:
            raise ValueError("repetitions must be positive")
        resolved = tuple(config.finalized() for config in configs)
        names = tuple(config.name for config in resolved)
        if len(set(names)) != len(names):
            raise ValueError("evaluation names must be unique")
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


def _plain_paths(value: PlainTree, prefix: str = "") -> dict[str, PlainTree]:
    """Flatten a plain tree into its leaves, by dotted path."""
    if isinstance(value, Mapping):
        return {
            path: leaf
            for key, child in value.items()
            for path, leaf in _plain_paths(
                child,
                f"{prefix}.{key}" if prefix else key,
            ).items()
        }
    if isinstance(value, Sequence) and not isinstance(value, str):
        return {
            path: leaf
            for index, child in enumerate(value)
            for path, leaf in _plain_paths(child, f"{prefix}.{index}").items()
        }
    return {prefix: value}


def _allowed_difference(path: str, override_paths: tuple[str, ...]) -> bool:
    """Return whether an arm may differ at ``path``."""
    return any(
        path == override or path.startswith(f"{override}.")
        for override in override_paths
    )


def _prefixed[V](prefix: str, values: Mapping[str, V]) -> dict[str, V]:
    """Return ``values`` with each key prefixed by its stage."""
    return {f"{prefix}.{key}": value for key, value in values.items()}


__all__ = [
    "CandidateExecutorProtocol",
    "CollectorProtocol",
    "Evaluation",
    "EvaluationRunner",
    "ExecutorProtocol",
    "NoOpExecutor",
    "PassthroughCollector",
]
