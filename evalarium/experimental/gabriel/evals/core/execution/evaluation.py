"""Executable evaluation orchestration."""
# pyright: reportAny=false, reportExplicitAny=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from dataclasses import field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

import hashlib
import inspect
import uuid

from configgle import Fig, Makeable, apply_overrides, traverse
from treekle import PlainTree, from_plain, to_plain

from evalarium.experimental.gabriel.campaigns.core.execution.runtime.capabilities import (
    LIFECYCLE_PHASES,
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
    config_digest,
)
from evalarium.experimental.gabriel.evals.core.definition.treatments import (
    TreatmentSpec,
)
from evalarium.experimental.gabriel.evals.core.evidence.candidates import (
    CandidateManifest,
)
from evalarium.experimental.gabriel.evals.core.evidence.runs import (
    EvaluationRun,
    TreatmentRun,
    aggregate_status,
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


def validate_controls(config: Evaluation.Config) -> None:
    """Reject treatment differences that are not declared as overrides."""
    base = config.finalized()
    treatments = [
        treatment
        for treatment in tuple(base.treatments)
        if isinstance(treatment, TreatmentSpec.Config)
    ]
    if len(treatments) < 2:
        return
    snapshots: list[tuple[str, dict[str, PlainTree]]] = []
    for treatment in treatments:
        arm = Evaluation.for_treatment(config, treatment.name)
        snapshots.append(
            (
                treatment.name,
                _plain_paths(
                    from_plain(to_plain(arm.config), dict[str, PlainTree]),
                ),
            ),
        )
    reference_name, reference = snapshots[0]
    for treatment_name, snapshot in snapshots[1:]:
        overrides = tuple(
            override.partition("=")[0]
            for treatment in treatments
            if treatment.name in {reference_name, treatment_name}
            for override in treatment.overrides
        )
        undeclared = sorted(
            path
            for path in set(reference) | set(snapshot)
            if reference.get(path) != snapshot.get(path)
            and not _allowed_difference(path, overrides)
        )
        if undeclared:
            raise ValueError(
                "treatments differ outside declared overrides: "
                f"{reference_name} vs {treatment_name}: "
                + ", ".join(undeclared),
            )


@runtime_checkable
class ExecutorProtocol(Protocol):
    """Injectable execution backend invoked by ``Evaluation.run()``."""

    def execute(
        self,
        eval_run: Evaluation,
        *,
        run_id: str,
        plan: ExecutionPlan | None = None,
    ) -> ExecutionResult:
        """Execute an evaluation run.

        Args:
          eval_run: The evaluation.
          run_id: The run.
          plan: The prepared plan; the executor prepares one when not given.

        Returns:
          result: The normalized execution result.

        """
        ...


@runtime_checkable
class CandidateExecutorProtocol(ExecutorProtocol, Protocol):
    """An executor that can run against a campaign's candidate output."""

    def execute_with_candidate(
        self,
        eval_run: Evaluation,
        *,
        run_id: str,
        plan: ExecutionPlan,
        candidate: Mapping[str, PlainTree],
    ) -> ExecutionResult:
        """Execute against the candidate a campaign produced.

        Args:
          eval_run: The evaluation.
          run_id: The run.
          plan: The prepared plan.
          candidate: The campaign's candidate context.

        Returns:
          result: The normalized execution result.

        """
        ...


@runtime_checkable
class CollectorProtocol(Protocol):
    """Injectable result collector invoked after execution."""

    def collect(
        self,
        eval_run: Evaluation,
        *,
        execution: ExecutionResult,
        run_id: str,
    ) -> ExecutionResult:
        """Collect metrics and artifacts for an execution.

        Args:
          eval_run: The evaluation.
          execution: The executor's result.
          run_id: The run.

        Returns:
          result: The normalized result.

        """
        ...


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
            diagnostics={"note": self.note, "treatment": eval_run.treatment.name},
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
        treatment_name: str | None = None,
        base_config_sha256: str | None = None,
    ) -> None:
        # pragma: no mutate[diagnostic-text] start -- Error wording is for people.
        if not config.name.strip() or not config.objective.strip():
            raise ValueError("eval name and objective must not be empty")
        if config.repetitions < 1:
            raise ValueError("eval repetitions must be positive")
        unknown = [
            phase for phase in config.lifecycle_phases if phase not in LIFECYCLE_PHASES
        ]
        if unknown:
            raise ValueError("unsupported lifecycle phases: " + ", ".join(unknown))
        # pragma: no mutate end
        # A direct evaluation has no treatment overlay, so its resolved
        # definition is also the base definition. ``for_treatment`` supplies
        # the original protocol digest when constructing an overlaid arm.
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
        self.treatments, self.treatment = _select_treatment(config, treatment_name)
        self.treatment_overrides = self.treatment.overrides
        self.repetitions = config.repetitions
        self.runtime = config.runtime.make()
        self.sagent = self.treatment.sagent or self.runtime.sagent
        self.budget = config.budget.make()
        self.executor = (
            config.executor.make()
            if config.executor is not None
            else NoOpExecutor.Config().make()
        )
        self.collector = (
            config.collector.make()
            if config.collector is not None
            else PassthroughCollector.Config().make()
        )
        self.lifecycle = (
            config.lifecycle.make() if config.lifecycle is not None else None
        )
        self.lifecycle_phases = config.lifecycle_phases
        self.prompt = config.prompt.make() if config.prompt is not None else None
        self.output_dir = config.output_dir
        if (
            self.treatment.target_name is not None
            and self.runtime.targets
            and self.treatment.target_name not in self.runtime.targets
        ):
            raise ValueError(
                f"treatment {self.treatment.name!r} selects unknown target "
                f"{self.treatment.target_name!r}",
            )

    @classmethod
    def for_treatment(
        cls,
        config: Config,
        treatment_name: str,
    ) -> Evaluation:
        """Resolve one treatment without adding execution state to Config."""
        base = config.copy_tree()
        base_config_sha256 = config_digest(base)
        arm = config.copy_tree()
        selected = _select_treatment(arm, treatment_name)[1]
        if selected.overrides:
            apply_overrides(arm, list(selected.overrides))
        for match in traverse(arm, Fig, recurse=True):
            object.__setattr__(match.config, "_finalized", False)
        arm.finalize()
        return cls(
            arm,
            treatment_name=treatment_name,
            base_config_sha256=base_config_sha256,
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
        """The Trackinizer target selected by this treatment, if any."""
        if self.treatment.target_name is None:
            return None
        return self.runtime.targets.get(self.treatment.target_name)

    def render_prompt(self) -> tuple[str, tuple[str, ...], str | None]:
        """Compose the ordered prompt sources and hash them.

        The campaign prompt comes first, then the evaluation and treatment
        prompts; a missing file is skipped.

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
        parts.extend(_prompt_parts(self.treatment.prompt))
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
        """Return campaign and evaluation skill files, deduplicated.

        Returns:
          paths: The skill files, in declaration order.

        """
        paths: list[Path] = []
        for campaign in self.campaigns.values():
            paths.extend(campaign.config.skills)
        paths.extend(self.config.skills)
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
    ) -> ExecutionPlan:
        """Build the plan shared by the lifecycle, integrations, and executor.

        Args:
          run_id: The run.
          native_revisions: The pinned native checkouts' revisions.

        Returns:
          plan: The rendered prompt, digests, environments, and limits; each
            treatment integration may add session variables.

        """
        rendered_prompt, prompt_sources, prompt_sha256 = self.render_prompt()
        try:
            launcher_env = self.runtime.local_launcher_environment()
        except ValueError:
            launcher_env = dict(self.runtime.config.launcher_environment)
        plan = ExecutionPlan(
            campaigns=self.campaigns,
            run_id=run_id,
            output_dir=(self.output_dir or Path(".runs"))
            / self.name
            / self.treatment.name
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
            treatment_overrides=self.treatment_overrides,
            treatment_factors={
                factor.name: factor.value for factor in self.treatment.factors
            },
            treatment_integrations={
                integration.name: dict(integration.settings)
                for integration in self.treatment.integrations
            },
            base_config_sha256=self.base_config_sha256,
            resolved_config_sha256=self.resolved_config_sha256,
        )
        session_env = dict(plan.session_env)
        for integration in self.treatment.integrations:
            if integration.session_env_builder is not None:
                session_env.update(integration.session_env_builder(plan))
        return replace(plan, session_env=session_env)

    def run(self, *, run_id: str | None = None) -> RunReceipt:
        """Execute the configured arm and emit a standard receipt.

        Args:
          run_id: The run; generated from the treatment when not given.

        Returns:
          receipt: The run's outcome, its provenance holding the config,
            prompt and skill digests, and lifecycle evidence; also written to
            the output directory when one is set.

        """
        resolved_run_id = run_id or f"{self.treatment.name}-{uuid.uuid4().hex[:8]}"
        native_revisions: dict[str, str] = {}
        if self.runtime.require_native_runtimes and self.runtime.native_runtimes:
            validate_native_runtimes(self.runtime.native_runtimes)
            native_revisions = {
                name: runtime.revision
                for name, runtime in self.runtime.native_runtimes.items()
            }
        plan = self.prepare_plan(
            run_id=resolved_run_id,
            native_revisions=native_revisions,
        )
        for integration in self.treatment.integrations:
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
            treatment=self.treatment.name,
            run_id=resolved_run_id,
        )
        provenance: dict[str, PlainTree] = {
            **receipt.provenance,
            "config": from_plain(to_plain(self.config), dict[str, PlainTree]),
            "treatment_overrides": list(plan.treatment_overrides),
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
        if self.output_dir is not None:
            final_receipt.write(self.output_dir / f"{resolved_run_id}.json")
        return final_receipt


def _select_treatment(
    config: Evaluation.Config,
    treatment_name: str | None = None,
) -> tuple[tuple[TreatmentSpec, ...], TreatmentSpec]:
    """Return the declared treatments and the one this invocation runs."""
    declared = tuple(item.make() for item in config.treatments)
    names = {treatment.name for treatment in declared}
    if len(names) != len(declared):
        raise ValueError(
            "evaluation treatment names must be unique",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
        )
    if not declared:
        raise ValueError(
            "evaluation requires a treatment arm",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
        )
    if treatment_name is not None:
        if treatment_name not in names:
            raise ValueError(
                f"selected treatment {treatment_name!r} is not declared",
            )
        return declared, next(
            t for t in declared if t.name == treatment_name
        )
    return declared, declared[0]


class EvaluationProtocolRunner:
    """Execute every declared treatment from one evaluation protocol.

    Each arm receives a fresh copy of the protocol, applies only its own typed
    treatment overlays before finalizing, and emits an independent receipt. This runner
    owns arm expansion; campaign and benchmark executors remain unchanged.
    """

    @classmethod
    def validate_controls(cls, config: Evaluation.Config) -> None:
        """Validate that treatment differences are explicitly declared."""
        validate_controls(config)

    @classmethod
    def run(
        cls,
        config: Evaluation.Config,
        *,
        run_id_prefix: str | None = None,
    ) -> tuple[RunReceipt, ...]:
        """Resolve and execute all protocol treatments in declaration order.

        Args:
          config: The protocol.
          run_id_prefix: Each run's id prefix; the evaluation's name by default.

        Returns:
          receipts: One receipt per treatment.

        """
        cls.validate_controls(config)
        base = config.finalized()
        names = [
            treatment.name
            for treatment in tuple(base.treatments)
            if isinstance(treatment, TreatmentSpec.Config)
        ]
        prefix = run_id_prefix or base.name
        receipts: list[RunReceipt] = []
        for name in names:
            receipts.append(
                Evaluation.for_treatment(config, name).run(run_id=f"{prefix}-{name}")
            )
        return tuple(receipts)

    @classmethod
    def run_matrix(  # pragma: no cover -- live campaign matrix orchestration boundary.
        cls,
        config: Evaluation.Config,
        *,
        run_id_prefix: str | None = None,
    ) -> EvaluationRun:
        """Execute treatments and repetitions as one aggregate evaluation.

        ``run`` retains the upstream one-receipt-per-treatment API. This
        explicit matrix entry point preserves the local repetition-aware
        orchestration without changing that existing contract.

        Args:
          cls: Evaluation configuration class.
          config: Evaluation configuration to execute.
          run_id_prefix: Optional prefix for child run identifiers.

        Returns:
          run: Aggregate evaluation run record.

        """
        cls.validate_controls(config)
        base = config.finalized()
        declared, _invoked = _select_treatment(base)
        treatment_names = tuple(item.name for item in declared)
        prefix = run_id_prefix or base.name
        treatment_runs: list[TreatmentRun] = []
        for treatment_name in treatment_names:
            for repetition in range(1, base.repetitions + 1):
                child_run_id = f"{prefix}-{treatment_name}-r{repetition}"
                receipt_ref = (
                    str(base.output_dir / f"{child_run_id}.json")
                    if base.output_dir is not None
                    else None
                )
                try:
                    receipt = Evaluation.for_treatment(
                        config,
                        treatment_name,
                    ).run(run_id=child_run_id)
                except Exception as error:  # noqa: BLE001 -- Preserve partial batch state.
                    treatment_runs.append(
                        TreatmentRun(
                            evaluation_run_id=prefix,
                            run_id=child_run_id,
                            treatment=treatment_name,
                            repetition=repetition,
                            status="failed",
                            receipt_ref=receipt_ref,
                            failure_reason=str(error),
                        ),
                    )
                    continue
                treatment_runs.append(
                    TreatmentRun(
                        evaluation_run_id=prefix,
                        run_id=child_run_id,
                        treatment=treatment_name,
                        repetition=repetition,
                        status=receipt.status,
                        receipt=receipt,
                        receipt_ref=receipt_ref,
                        failure_reason=receipt.failure_reason,
                    ),
                )
        result = EvaluationRun(
            evaluation=base.name,
            run_id=prefix,
            status=aggregate_status(treatment_runs),
            treatment_runs=tuple(treatment_runs),
            config_sha256=Evaluation.config_digest(base),
        )
        if base.output_dir is not None:
            base.output_dir.mkdir(parents=True, exist_ok=True)
            result.write(base.output_dir / f"{prefix}.evaluation.json")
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
    "EvaluationProtocolRunner",
    "ExecutorProtocol",
    "NoOpExecutor",
    "PassthroughCollector",
    "validate_controls",
]
