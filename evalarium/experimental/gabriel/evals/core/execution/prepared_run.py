"""The PreparedRun handoff from Evaluation to executors and integrations."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import hashlib
import os
import shlex

from treekle import PlainTree

from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.campaigns.core.execution.inputs import (
    list_campaign_input_recipe_files,
)
from evalarium.experimental.gabriel.shared.lib.files import sha256
from evalarium.experimental.gabriel.shared.prompts import render_prompts
from evalarium.experimental.gabriel.shared.runtime import (
    EvaluationRuntime,
    NativeCheckout,
    TrackinizerGraph,
)


if TYPE_CHECKING:
    from evalarium.experimental.gabriel.shared.prompts import Prompt
    from evalarium.experimental.gabriel.shared.runtime.definition.execution_budget import (
        ExecutionBudget,
    )


class _SessionIntegration(Protocol):
    """Integration fields the prepared run reads."""

    name: str
    settings: dict[str, PlainTree]
    session_env_builder: Callable[[PreparedRun], Mapping[str, str]] | None


@dataclass(frozen=True, slots=True, kw_only=True)
class PreparedRun:
    """Prepared handoff passed from Evaluation to executors and integrations.

    Built once per run so that rendered prompt bytes, SHA-256 provenance,
    resolved target, timeout bounds, and environments never diverge between
    ``Evaluation.run()`` and the executor that invokes the native CLI.
    """

    campaigns: Mapping[str, Campaign]
    run_id: str
    output_dir: Path
    rendered_prompt: str
    prompt_sources: tuple[str, ...]
    prompt_sha256: str | None
    skill_sources: tuple[str, ...]
    skill_digests: Mapping[str, str]
    launcher_env: Mapping[str, str]
    session_env: Mapping[str, str]
    timeout_seconds: float | None
    native_revisions: Mapping[str, str]
    native_runtimes: Mapping[str, NativeCheckout] = field(
        default_factory=dict[str, NativeCheckout],
    )
    selected_target: TrackinizerGraph | None
    input_digests: Mapping[str, str] = field(default_factory=dict[str, str])
    integrations: Mapping[str, Mapping[str, PlainTree]] = field(
        default_factory=dict[str, Mapping[str, PlainTree]],
    )
    base_config_sha256: str | None = None
    resolved_config_sha256: str | None = None

    @property
    def primary_campaign(self) -> Campaign | None:
        """Return the first campaign for a native single-session launcher."""
        return next(iter(self.campaigns.values()), None)


def render_evaluation_prompt(
    prompt: Prompt | None,
    campaigns: Mapping[str, Campaign],
) -> tuple[str, tuple[str, ...], str | None]:
    """Compose the ordered prompt sources and hash them.

    The evaluation prompt is the complete rendered prompt when it is set.
    Campaign prompts are used only when the evaluation declares none. A
    missing file is skipped.

    Args:
      prompt: The evaluation prompt, if one is declared.
      campaigns: Made campaigns whose prompts are used when ``prompt`` is unset.

    Returns:
      rendered: The composed prompt.
      sources: The files it came from.
      digest: Its SHA-256 digest, or ``None`` when empty.

    """
    if prompt is not None:
        rendered, sources = render_prompts(prompt)
    else:
        rendered, sources = render_prompts(
            *(campaign.prompt for campaign in campaigns.values()),
        )
    if not rendered:
        return "", (), None
    return (
        rendered,
        tuple(str(path) for path in sources),
        hashlib.sha256(rendered.encode()).hexdigest(),
    )


def declared_skill_paths(campaigns: Mapping[str, Campaign]) -> tuple[Path, ...]:
    """Return campaign skill files, deduplicated.

    Args:
      campaigns: Made campaigns whose skills are declared.

    Returns:
      paths: The skill files, in declaration order.

    """
    paths: list[Path] = []
    for campaign in campaigns.values():
        paths.extend(campaign.skills)
    return tuple(dict.fromkeys(paths))


def skill_digests(campaigns: Mapping[str, Campaign]) -> dict[str, str]:
    """Hash the declared skills that exist, without loading them into the prompt.

    Args:
      campaigns: Made campaigns whose skills are declared.

    Returns:
      digests: Each skill's SHA-256 digest, by path.

    """
    return {
        str(path): sha256(path)
        for path in declared_skill_paths(campaigns)
        if path.is_file()
    }


def input_digests(
    inputs: tuple[Path, ...],
    campaigns: Mapping[str, Campaign],
) -> dict[str, str]:
    """Hash readable campaign and evaluation provenance files.

    Args:
      inputs: Eval-owned provenance files.
      campaigns: Made campaigns whose input manifests may declare more files.

    Returns:
      digests: Each readable input's SHA-256 digest, by file name.

    Missing or unreadable paths are omitted to preserve the existing
    prompt-contract behavior. Required-resource enforcement belongs to the
    native runtime that owns that resource, not to this path collector.

    """
    paths = list(inputs)
    for campaign in campaigns.values():
        paths.extend(list_campaign_input_recipe_files(campaign.input_manifest))
    digests: dict[str, str] = {}
    for path in dict.fromkeys(paths):
        if not path.is_file():
            continue
        try:
            digests[path.name] = sha256(path)
        except OSError:
            continue
    return digests


def build_prepared_run(
    *,
    name: str,
    campaigns: Mapping[str, Campaign],
    prompt: Prompt | None,
    inputs: tuple[Path, ...],
    runtime: EvaluationRuntime,
    budget: ExecutionBudget,
    integrations: Sequence[_SessionIntegration],
    target: TrackinizerGraph | None,
    evaluation_output_dir: Path | None,
    run_id: str,
    native_revisions: Mapping[str, str] | None = None,
    output_dir: Path | None = None,
    base_config_sha256: str | None = None,
    resolved_config_sha256: str | None = None,
) -> PreparedRun:
    """Build the prepared run shared by Trackinizer phases, integrations, and executor.

    Args:
      name: The evaluation name.
      campaigns: Made campaigns for this run.
      prompt: The evaluation prompt, if one is declared.
      inputs: Eval-owned provenance files.
      runtime: Made launch settings.
      budget: Made session budget.
      integrations: Made integration bindings.
      target: The Trackinizer graph, if one is selected.
      evaluation_output_dir: Output directory stored on the evaluation.
      run_id: The run.
      native_revisions: The pinned native checkouts' revisions.
      output_dir: Directory for this run's outputs.
      base_config_sha256: Digest of the config before local path overlays.
      resolved_config_sha256: Digest of the resolved config.

    Returns:
      prepared_run: The rendered prompt, digests, environments, and limits; each
        integration may add session variables.

    """
    rendered_prompt, prompt_sources, prompt_sha256 = render_evaluation_prompt(
        prompt,
        campaigns,
    )
    try:
        launcher_env = runtime.local_launcher_environment()
    except ValueError:
        launcher_env = dict(runtime.launcher_environment)
    prepared_run = PreparedRun(
        campaigns=campaigns,
        run_id=run_id,
        output_dir=(output_dir or evaluation_output_dir or Path(".runs"))
        / name
        / name
        / run_id,
        rendered_prompt=rendered_prompt,
        prompt_sources=prompt_sources,
        prompt_sha256=prompt_sha256,
        skill_sources=tuple(str(path) for path in declared_skill_paths(campaigns)),
        skill_digests=skill_digests(campaigns),
        launcher_env=launcher_env,
        session_env=dict(runtime.knowop.session_environment),
        timeout_seconds=budget.session_limit(),
        native_revisions=dict(native_revisions or {}),
        native_runtimes=dict(runtime.native_runtimes),
        selected_target=target,
        input_digests=input_digests(inputs, campaigns),
        integrations={
            integration.name: dict(integration.settings) for integration in integrations
        },
        base_config_sha256=base_config_sha256,
        resolved_config_sha256=resolved_config_sha256,
    )
    session_env = dict(prepared_run.session_env)
    for integration in integrations:
        if integration.session_env_builder is not None:
            session_env.update(integration.session_env_builder(prepared_run))
    session_env.update(runtime_session_env(prepared_run))
    return replace(prepared_run, session_env=session_env)


def runtime_session_env(prepared_run: PreparedRun) -> dict[str, str]:
    """Return generic session values resolved from the evaluation runtime.

    Args:
      prepared_run: Prepared run whose target and native checkouts are already filled.

    Returns:
      environment: Trax and optional PriML session values.

    """
    env: dict[str, str] = {}
    if prepared_run.selected_target is not None:
        env["TRAX_EXECUTABLE"] = prepared_run.selected_target.trax_invocation()
    priml = prepared_run.native_runtimes.get("priml")
    if priml is not None:
        env["PRIML_RESULT_RUNNER"] = _priml_result_runner(priml)
    return env


def _priml_result_runner(target: NativeCheckout) -> str:
    interpreter = target.python or target.executable
    source_paths = target.source_paths or (target.repository,)
    if interpreter is None:
        raise ValueError("PriML runtime must declare python or executable")
    pythonpath = os.pathsep.join(str(path) for path in source_paths)
    return shlex.join(
        ["env", f"PYTHONPATH={pythonpath}", str(interpreter), "-m", "priml"],
    )


__all__ = [
    "PreparedRun",
    "build_prepared_run",
    "declared_skill_paths",
    "input_digests",
    "render_evaluation_prompt",
    "runtime_session_env",
    "skill_digests",
]
