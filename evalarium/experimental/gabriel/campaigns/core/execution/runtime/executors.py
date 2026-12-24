"""Configgle-native executor wrappers over KnowOp and Trackinizer adapters.

These classes contain zero reimplemented native logic: they translate a
prepared ``ExecutionPlan`` (built once by ``Evaluation``) directly into the
existing native adapter calls (``campaigns.core.execution.adapters.{knowop,trackinizer}``
and ``campaigns.core.execution.runtime.preflight``).
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from configgle import Fig, Makeable

from evalarium.experimental.gabriel.campaigns.core.execution.adapters.knowop.session import (
    KnowOpHostConnection,
    KnowOpRunSpec,
    run_knowop,
)
from evalarium.experimental.gabriel.campaigns.core.execution.adapters.trackinizer.lifecycle import (
    TrackinizerLifecycleAdapter,
)
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.native_runtime import (
    require_capabilities,
)
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.preflight import (
    validate_knowop_topology,
)
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.results import (
    ExecutionResult,
)


if TYPE_CHECKING:
    from collections.abc import Mapping

    from treekle import PlainTree

    from evalarium.experimental.gabriel.campaigns.core.definition.campaign import (
        Campaign,
    )
    from evalarium.experimental.gabriel.evals.core import Evaluation, ExecutionPlan
    from evalarium.experimental.gabriel.shared.runtime import (
        TrackinizerTarget,
    )


def build_trackinizer_lifecycle(
    target: TrackinizerTarget,
) -> TrackinizerLifecycleAdapter:
    """Build the native TrackinizerLifecycleAdapter from a Configgle target."""
    return TrackinizerLifecycleAdapter(
        target=target,
        initial_export=target.config.initial_export,
        final_export=target.config.final_export,
    )


class KnowOpNativeExecutor:
    """Submit an Evaluation to KnowOp using Configgle-native runtime settings."""

    class Config(Fig["KnowOpNativeExecutor"]):
        dry_run: bool = True
        """Build the plan without submitting native work unless disabled."""

        knowop: Path | None = None
        """Path to the KnowOp CLI executable (None = runtime value 'knowop' or 'knowop')."""

        submit_only: bool = False
        """If True, return immediately after session submission."""

        connection_check: bool | None = None
        """Verify approved KnowOp host connectivity (None = inherit from KnowOpRuntime)."""

        initial_prompt: str = ""
        """Optional first user task delivered through KnowOp's session relay."""

        sagent_args: tuple[str, ...] = ()
        """Additional opaque Sagent CLI args appended after runtime.sagent settings."""

        cwd: Path | None = None
        """Optional local working directory for KnowOp launcher."""

        lifecycle_phases: tuple[str, ...] = ()
        """Target lifecycle phases requested around native execution."""

        lifecycle_factory: Makeable[object] | None = None
        """Optional lifecycle implementation for the selected target."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.dry_run = config.dry_run
        self.knowop = config.knowop
        self.submit_only = config.submit_only
        self.connection_check = config.connection_check
        self.initial_prompt = config.initial_prompt
        self.sagent_args = tuple(config.sagent_args)
        self.cwd = config.cwd
        self.lifecycle_phases = config.lifecycle_phases
        self.lifecycle_factory = config.lifecycle_factory

    def lifecycle_for(self, eval_run: Evaluation) -> TrackinizerLifecycleAdapter | None:
        """Build the lifecycle for the evaluation's selected native target."""
        target = eval_run.selected_target
        if self.lifecycle_factory is not None:
            return self.lifecycle_factory.make()
        if target is None:
            return None
        return build_trackinizer_lifecycle(target)

    def execute(
        self,
        eval_run: Evaluation,
        *,
        run_id: str,
        plan: ExecutionPlan | None = None,
    ) -> ExecutionResult:
        """Submit the evaluation to KnowOp as a Sagent session.

        Args:
          eval_run: The evaluation.
          run_id: The run.
          plan: The prepared plan; prepared here when not given.

        Returns:
          result: The session and its artifacts; a ``dry_run`` result unless
            submission is enabled; or why it failed.

        Raises:
          DeploymentPreflightError: If the placement cannot run this campaign.

        """
        if self.dry_run:
            return ExecutionResult(
                status="dry_run",
                diagnostics={
                    "note": (
                        "KnowOp submission disabled; set executor.dry_run=false to execute native work."  # pragma: no mutate[diagnostic-text] -- The note is for people.
                    ),
                    "evaluation": eval_run.name,
                },
                run_id=run_id,
            )
        resolved_plan = plan or eval_run.prepare_plan(run_id=run_id)
        knowop_cfg = eval_run.runtime.knowop.config
        values = eval_run.runtime.values
        knowop_exec = self.knowop or Path(values.get("knowop", "knowop"))
        profile = knowop_cfg.profile
        host = knowop_cfg.host
        remote_cwd = knowop_cfg.remote_cwd
        result_path = values.get("result_path") or ""
        check_connection = (
            knowop_cfg.connection_check
            if self.connection_check is None
            else self.connection_check
        )

        target = resolved_plan.selected_target
        session_environment = dict(resolved_plan.session_env)
        if target is not None:
            session_environment.update(target.execution_environment())
            if target.graph:
                session_environment.setdefault("TRACKINIZER_GRAPH", target.graph)

        placement = {
            "knowop_host": host,
            "knowop_remote_cwd": remote_cwd,
            "knowop_placement": knowop_cfg.placement or ("host" if host else "current"),
            "knowop_network_scope": knowop_cfg.network_scope,
            "knowop_filesystem_scope": knowop_cfg.filesystem_scope,
        }
        preflight_values = {
            **values,
            **{name: value for name, value in placement.items() if value},
        }
        remote = validate_knowop_topology(
            values=preflight_values,
            session_environment=session_environment,
            endpoint_url="" if target is None else target.endpoint_url(),
        )

        host_connection: KnowOpHostConnection | None = None
        try:
            environment = dict(resolved_plan.launcher_env)
            if knowop_cfg.manage_host:
                if not host or not profile:
                    raise ValueError(  # noqa: TRY301 -- The handler below makes it a failed result.
                        "managed KnowOp host requires knowop_host and knowop_profile",
                    )
                host_environment = dict(environment)
                if target is not None:
                    host_environment.update(target.secret_execution_environment())
                    host_environment.update(target.execution_environment())
                host_connection = KnowOpHostConnection.start(
                    knowop=knowop_exec,
                    profile=profile,
                    host=host,
                    environment=host_environment,
                    log_path=resolved_plan.output_dir / "knowop-host.log",
                    timeout_seconds=300.0,
                )

            if knowop_cfg.session_environment_mode == "native":
                knowop_runtime = eval_run.runtime.native_runtimes.get("knowop")
                if knowop_runtime is None:
                    raise RuntimeError(  # noqa: TRY301 -- The handler below makes it a failed result.
                        "native session environment requires a pinned KnowOp runtime",
                    )
                require_capabilities(
                    knowop_runtime.config.capabilities,
                    ("knowop.process_environment.v1",),
                    owner="KnowOp",
                )

            native_time_limit = resolved_plan.timeout_seconds
            wait_timeout = eval_run.budget.bounded_duration(
                values.get("timeout_seconds"),
            )
            if wait_timeout is None and native_time_limit is not None:
                wait_timeout = native_time_limit + knowop_cfg.shutdown_grace_seconds

            target_values = target.execution_context() if target is not None else {}
            system_prompt = _compose_knowop_system_prompt(
                eval_run,
                resolved_plan,
                knowop_executable=knowop_exec,
                knowop_profile=profile,
                knowop_host=host if remote else "",
                result_path=result_path,
                native_time_limit=native_time_limit,
                target_values=target_values,
                session_environment=session_environment,
                session_environment_mode=knowop_cfg.session_environment_mode,
            )

            sagent_args = eval_run.sagent.as_cli_args() + self.sagent_args
            trax = values.get("trax") or ""
            launcher_cwd = values.get("launcher_cwd") or ""
            local_cwd = "" if remote else values.get("cwd") or ""
            cwd = self.cwd or (
                Path(launcher_cwd)
                if launcher_cwd
                else (Path(local_cwd) if local_cwd else None)
            )
            resolved_remote_cwd = remote_cwd or local_cwd
            submit_only = values.get("submit_only")
            wait = not self.submit_only and (
                submit_only is None
                or submit_only.strip().lower() not in {"1", "true", "yes"}
            )

            result = run_knowop(
                KnowOpRunSpec(
                    knowop=knowop_exec,
                    sagent_args=sagent_args,
                    cwd=cwd,
                    profile=profile,
                    host=host if remote else "",
                    check_connection=check_connection,
                    remote_cwd=resolved_remote_cwd,
                    environment=environment,
                    session_environment=session_environment,
                    session_environment_mode=knowop_cfg.session_environment_mode,
                    system_prompt=system_prompt,
                    initial_prompt=self.initial_prompt,
                    session_name=(
                        f"{eval_run.primary_campaign.name if eval_run.primary_campaign is not None else eval_run.name}"
                        f"-{eval_run.name}-{run_id[:8]}"
                    ),
                    trax=Path(trax) if trax else None,
                    time_limit=_time_limit(native_time_limit),
                    timeout_seconds=wait_timeout,
                    wait=wait,
                    log_path=resolved_plan.output_dir / "knowop.log",
                ),
            )
        except Exception as error:  # noqa: BLE001 -- Any native failure becomes a failed result.
            return ExecutionResult(
                status="failed",
                failure_reason=f"{type(error).__name__}: {error}",
                run_id=run_id,
            )
        finally:
            if host_connection is not None:
                host_connection.stop()

        if result.session_id is None:
            return ExecutionResult(
                status="failed",
                failure_reason="KnowOp completed without returning a session id",
                artifacts={"log": str(result.log_path)},
                run_id=run_id,
            )

        artifacts: dict[str, PlainTree] = {"log": str(result.log_path)}
        if resolved_plan.prompt_sha256 is not None:
            artifacts["prompt_sha256"] = resolved_plan.prompt_sha256
        if resolved_plan.prompt_sources:
            artifacts["prompt_sources"] = list(resolved_plan.prompt_sources)
        if resolved_plan.skill_sources:
            artifacts["skill_sources"] = list(resolved_plan.skill_sources)
        if result_path:
            artifacts["campaign_result"] = result_path

        return ExecutionResult(
            status=("complete" if result.waited else "submitted"),
            native_ids={"knowop_session": result.session_id},
            artifacts=artifacts,
            diagnostics={"returncode": result.returncode, "waited": result.waited},
            native_revisions=dict(resolved_plan.native_revisions),
            run_id=run_id,
        )


__all__ = ["KnowOpNativeExecutor", "build_trackinizer_lifecycle"]


def _time_limit(seconds: float | None) -> str:
    """Render a normalized budget duration for KnowOp's native CLI."""
    if seconds is None:
        return ""
    whole = int(seconds)
    if seconds != whole:
        raise ValueError("KnowOp time limits must be whole seconds")
    return str(whole)


def _declared_input_contract(campaign: Campaign | None) -> str:
    """Return the campaign's declarative input files for the remote coordinator."""
    if campaign is None:
        return ""
    paths = campaign.declared_input_paths()
    if not paths:
        return ""
    chunks: list[str] = []
    for path in dict.fromkeys(paths):
        try:
            chunks.append(f"# {path}\n{path.read_bytes().decode().strip()}")
        except OSError:
            continue
    return "\n\n".join(chunks)


def _compose_knowop_system_prompt(
    eval_run: Evaluation,
    plan: ExecutionPlan,
    *,
    knowop_executable: Path,
    knowop_profile: str,
    knowop_host: str,
    result_path: str,
    native_time_limit: float | None,
    target_values: Mapping[str, str],
    session_environment: Mapping[str, str],
    session_environment_mode: str,
) -> str:
    """Assemble the authoritative system prompt passed to KnowOp."""
    if native_time_limit is not None:
        drain_seconds = (
            native_time_limit * 0.2
            if native_time_limit < 120
            else max(120, min(300, native_time_limit * 0.2))
        )
        child_deadline = native_time_limit - drain_seconds
        deadline_lines = (
            f"- Parent session limit: {int(native_time_limit)} seconds\n"
            f"- Reserve at least {int(drain_seconds)} seconds for result drain\n"
            f"- Child-work deadline: stop submitting work by {int(child_deadline)} seconds\n"
        )
    else:
        deadline_lines = (
            "- Parent session limit: provider-defined; reserve drain time explicitly\n"
        )
    target_lines = "".join(
        f"- {name}: {value}\n" for name, value in sorted(target_values.items())
    )
    target_instructions = (
        f"Resolved native target context (authoritative):\n{target_lines}"
        if target_lines
        else ""
    )
    trax_invocation = target_values.get("Trax executable")
    tool_instructions = (
        "When invoking the target's native tools, use the exact command "
        f"provided above: {trax_invocation}. Do not use a saved default "
        "or an unqualified executable.\n"
        if trax_invocation is not None
        else ""
    )
    input_contract = _declared_input_contract(plan.primary_campaign)
    objective_instructions = (
        "Resolved evaluation objective (authoritative):\n"
        f"{eval_run.objective}\n"
        if eval_run.objective
        else ""
    )
    base_prompt = plan.rendered_prompt
    for key, value in plan.session_env.items():
        base_prompt = base_prompt.replace(f"{{{{{key}}}}}", value)
    session_env_section = ""
    if session_environment_mode == "prompt" and session_environment:
        env_lines = "".join(
            f"- {name}={value}\n" for name, value in sorted(session_environment.items())
        )
        session_env_section = (
            f"Authoritative session environment (use these exact values):\n{env_lines}"
        )
    parts = [
        base_prompt,
        (
            "\n\nResolved native execution target for this run (authoritative):\n"
            f"- KnowOp executable: {knowop_executable}\n"
            f"- KnowOp profile: {knowop_profile or '<unspecified>'}\n"
            f"- KnowOp host: {knowop_host or '<unspecified>'}\n"
            f"- Campaign result JSON: {result_path or '<declare result_path>'}\n"
            f"{deadline_lines}"
            f"{target_instructions}"
            f"{objective_instructions}"
            f"{session_env_section}"
            "When invoking native tools, use the authoritative values above; do "
            "not use saved defaults or another campaign.\n"
            f"{tool_instructions}"
        ),
    ]
    if input_contract:
        parts.append(
            "For native inputs, follow the input contract below exactly. Do not "
            "retype revisions from memory or invent a second acquisition recipe; "
            "record any acquisition failure before retrying.\n\n"
            "Authoritative campaign input contract:\n"
            f"{input_contract}\n",
        )
    return "".join(parts)
