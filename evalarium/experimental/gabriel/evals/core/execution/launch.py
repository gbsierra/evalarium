r"""Launch a Configgle-based campaign/eval factory with CLI overrides.

Resolves the factory with ``configgle.launch.resolve_config``, applies
overrides with ``configgle.apply_overrides``, runs it, and writes a
``rekursiv.run_receipt.v1`` local control receipt.

Examples:
  python -m evalarium.experimental.gabriel.evals.core.execution \
      evalarium.experimental.gabriel.evals.catalog.systemone_aircopbench.experiments.systemone \
      --override runtime.budget.max_cost_usd=2.0 --output-dir /opt/scratch/runs/pilot-out

"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, cast

import argparse
import importlib
import inspect

from configgle import apply_overrides
from configgle.launch import resolve_config

from evalarium.experimental.gabriel.campaigns.core.execution.executors import (
    KnowOpNativeExecutor,
)
from evalarium.experimental.gabriel.evals.core import Evaluation
from evalarium.experimental.gabriel.evals.core.execution.benchmark import (
    BenchmarkRunExecutor,
)
from evalarium.experimental.gabriel.shared.runtime import (
    EvaluationRuntime,
    ExecutionBudget,
    KnowOpSession,
    LocalRuntimeData,
    NativeCheckout,
    Trackinizer,
    TrackinizerGraph,
    load_local_runtime,
)


if TYPE_CHECKING:
    from collections.abc import Sequence

    from evalarium.experimental.gabriel.evals.core.evidence.receipts import (
        RunReceipt,
    )


def run_factory(
    factory_path: str,
    *,
    overrides: Sequence[str] = (),
    local_runtime: Path | None = None,
    output_dir: Path | None = None,
    run_id: str | None = None,
) -> RunReceipt:
    """Resolve, override, and run an evaluation factory.

    Args:
      factory_path: Dotted path to a zero-argument factory.
      overrides: ``PATH=VALUE`` config overrides.
      local_runtime: A ``runtime.local.json`` whose machine paths overlay the config.
      output_dir: Where receipts go.
      run_id: The run's id; generated when not given.

    Returns:
      receipt: The run's receipt.

    """
    config, resolved_output_dir = _configure(
        factory_path,
        overrides=overrides,
        local_runtime=local_runtime,
        output_dir=output_dir,
    )
    return _run(
        config,
        run_id=run_id,
        output_dir=resolved_output_dir,
        local_runtime=local_runtime,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run, print, or diff an evaluation factory from the command line.

    Args:
      argv: Command-line arguments; the process's by default.

    Returns:
      status: The process exit code.

    """
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").strip(),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    _add_arguments(parser)
    flags = cast("Flags", parser.parse_args(argv))
    config, resolved_output_dir = _configure(
        flags.config,
        overrides=flags.override,
        local_runtime=flags.local_runtime,
        output_dir=flags.output_dir,
    )
    if flags.diff_with is not None:
        other = _evaluation(flags.diff_with)
        stamp_run_identity(other, flags.diff_with)
        text = config.udiff(other, mode="fields")
    elif flags.print_only:
        text = config.pformat()
    else:
        receipt = _run(
            config,
            run_id=flags.run_id,
            output_dir=resolved_output_dir,
            local_runtime=flags.local_runtime,
        )
        text = f"{receipt.status}: eval={receipt.eval_id} run_id={receipt.run_id}"
    print(text)  # noqa: T201 -- The CLI writes its result to stdout.
    return 0


class Flags(Protocol):
    """Parsed command-line flags."""

    config: str
    override: list[str]
    local_runtime: Path | None
    output_dir: Path | None
    run_id: str | None
    print_only: bool
    diff_with: str | None


def _add_arguments(parser: argparse.ArgumentParser) -> None:
    """Register flags on ``parser``."""
    parser.add_argument(
        "config",
        help="Dotted path to a zero-arg factory returning Evaluation.Config.",
    )
    parser.add_argument(
        "--override",
        action="append",
        default=[],
        metavar="PATH=VALUE",
        help="Override a nested config field (repeatable).",
    )
    parser.add_argument(
        "--local-runtime",
        type=Path,
        default=None,
        help="Optional gitignored runtime.local.json.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory to write RunReceipt JSON.",
    )
    parser.add_argument(
        "--run-id",
        default=None,
        help="Optional explicit run identifier.",
    )
    parser.add_argument(
        "--print-only",
        action="store_true",
        help="Pretty-print the finalized config and exit.",
    )
    parser.add_argument(
        "--diff-with",
        default=None,
        help="Compare this config against another factory path (mode='fields').",
    )


def _evaluation(factory_path: str) -> Evaluation.Config:
    """Resolve a factory that must return an evaluation config."""
    config = resolve_config(factory_path)
    if not isinstance(config, Evaluation.Config):
        raise TypeError(
            f"'{factory_path}' returned {type(config).__name__}, "
            "expected Evaluation.Config",
        )
    return config


def derive_evaluation_name(factory_path: str) -> str:
    """Return the receipt id for a factory path.

    Args:
      factory_path: Dotted path to a zero-argument evaluation factory.

    Returns:
      name: ``<catalog>.<factory>``, such as ``wesearch_example.oscillator``.

    """
    module_name, function_name = factory_path.rsplit(".", 1)
    parts = module_name.split(".")
    family = (
        parts[parts.index("experiments") - 1] if "experiments" in parts else parts[-1]
    )
    return f"{family}.{function_name}"


def stamp_run_identity(config: Evaluation.Config, factory_path: str) -> None:
    """Fill a blank evaluation name and docstring from the factory.

    An explicit ``name`` or ``doc`` wins. Overrides applied before this call
    therefore keep their values.

    Args:
      config: Evaluation config returned by the factory.
      factory_path: Dotted path used to resolve that factory.

    """
    module_name, function_name = factory_path.rsplit(".", 1)
    if not config.name.strip():
        config.name = derive_evaluation_name(factory_path)
    if not config.doc.strip():
        function = getattr(importlib.import_module(module_name), function_name)
        docstring = inspect.getdoc(function) or ""
        if docstring:
            config.doc = docstring


def evaluation_from_factory(factory_path: str) -> Evaluation.Config:
    """Resolve a factory and stamp its run identity.

    Args:
      factory_path: Dotted path to a zero-argument evaluation factory.

    Returns:
      config: The factory config with ``name`` and ``doc`` filled when blank.

    """
    config = _evaluation(factory_path)
    stamp_run_identity(config, factory_path)
    return config


def _configure(
    factory_path: str,
    *,
    overrides: Sequence[str],
    local_runtime: Path | None,
    output_dir: Path | None,
) -> tuple[Evaluation.Config, Path | None]:
    """Resolve a factory and apply overrides, local runtime paths, and output."""
    config = _evaluation(factory_path)
    apply_overrides(config, list(overrides))
    stamp_run_identity(config, factory_path)
    if local_runtime is not None:
        _apply_local_runtime(config, load_local_runtime(local_runtime))
    resolved_output_dir = (
        output_dir.expanduser().resolve() if output_dir is not None else None
    )
    if resolved_output_dir is None and local_runtime is not None:
        local = load_local_runtime(local_runtime)
        if local.scratch_dir:
            resolved_output_dir = Path(local.scratch_dir).expanduser().resolve()
    return config, resolved_output_dir


def _apply_local_runtime(
    config: Evaluation.Config,
    local: LocalRuntimeData,
) -> None:
    """Apply portable local pins onto the evaluation Config tree."""
    runtime = config.runtime
    if not isinstance(runtime, EvaluationRuntime.Config):
        return

    knowop = runtime.knowop
    if (
        local.knowop.profile
        and isinstance(knowop, KnowOpSession.Config)
        and not knowop.profile
    ):
        knowop.profile = local.knowop.profile

    for owner, target in (
        ("knowop", local.knowop),
        ("sagent", local.sagent),
        ("priml", local.priml),
    ):
        native = runtime.native_runtimes.get(owner)
        if (
            native is None
            and owner == "priml"
            and target.repository
            and (target.python or target.executable)
        ):
            created = NativeCheckout.Config()
            created.owner = "priml"
            created.revision = target.revision or "local"
            runtime.native_runtimes["priml"] = created
            native = created
        if isinstance(native, NativeCheckout.Config) and target.revision:
            native.revision = target.revision

    trackinizer = runtime.trackinizer
    graph = trackinizer.graph if isinstance(trackinizer, Trackinizer.Config) else None
    if isinstance(graph, TrackinizerGraph.Config):
        local_target = local.trackinizer.get(graph.name)
        if local_target is not None and local_target.revision:
            graph.revision = local_target.revision
    _apply_local_values(config, local)
    if (
        local.knowop.executable
        and isinstance(
            config.executor,
            KnowOpNativeExecutor.Config,
        )
        and config.executor.knowop is None
    ):
        config.executor.knowop = Path(local.knowop.executable).expanduser().resolve()


def apply_local_machine_paths(
    evaluation: Evaluation,
    local: LocalRuntimeData,
) -> None:
    """Fill machine paths onto a made evaluation runtime."""
    runtime = evaluation.runtime
    if local.knowop.host and not runtime.knowop.host:
        runtime.knowop.host = local.knowop.host
    if local.knowop.profile and not runtime.knowop.profile:
        runtime.knowop.profile = local.knowop.profile

    for owner, target in (
        ("knowop", local.knowop),
        ("sagent", local.sagent),
        ("priml", local.priml),
    ):
        native = runtime.native_runtimes.get(owner)
        if native is not None:
            _apply_native_machine_paths(native, target)

    for name, target in local.trackinizer.items():
        native = runtime.native_runtimes.get(name)
        if native is not None:
            _apply_native_machine_paths(native, target)
    graph = runtime.trackinizer.graph
    if graph is not None:
        local_target = local.trackinizer.get(graph.name)
        if local_target is not None:
            if local_target.repository:
                graph.repository = Path(local_target.repository).expanduser().resolve()
            if local_target.executable:
                executable = str(Path(local_target.executable).expanduser().resolve())
                graph.command = (executable,)
                graph.trax_command = (executable,)
            if local_target.home:
                graph.home = Path(local_target.home).expanduser().resolve()
            if local_target.service_key_dir:
                graph.service_key_dir = (
                    Path(local_target.service_key_dir).expanduser().resolve()
                )
            if local_target.url and not graph.url:
                graph.url = local_target.url
                deployment = runtime.trackinizer.deployment
                if not deployment.url:
                    deployment.url = local_target.url
    values = {key.lower(): value for key, value in local.values.items()}
    trax = values.get("trax")
    if trax and graph is not None:
        graph.trax_command = (trax,)
    service_key_dir = values.get("service_key_dir")
    if service_key_dir and graph is not None and graph.service_key_dir is None:
        graph.service_key_dir = Path(service_key_dir).expanduser().resolve()


def _apply_local_values(config: Evaluation.Config, local: LocalRuntimeData) -> None:
    """Move remaining local scalar keys onto their typed owners."""
    values = {key.lower(): value for key, value in local.values.items()}
    runtime = config.runtime
    if isinstance(runtime, EvaluationRuntime.Config) and isinstance(
        runtime.budget,
        ExecutionBudget.Config,
    ):
        if "time_limit" in values and runtime.budget.time_limit is None:
            runtime.budget.time_limit = values["time_limit"]
        if "timeout_seconds" in values and runtime.budget.timeout_seconds is None:
            runtime.budget.timeout_seconds = values["timeout_seconds"]
    executor = config.executor
    if isinstance(executor, KnowOpNativeExecutor.Config):
        knowop = values.get("knowop")
        if knowop and executor.knowop is None:
            executor.knowop = Path(knowop).expanduser()
        cwd = values.get("launcher_cwd") or values.get("cwd")
        if cwd and executor.cwd is None:
            executor.cwd = Path(cwd).expanduser()
        result_path = values.get("result_path")
        if result_path and executor.result_path is None:
            executor.result_path = Path(result_path).expanduser()
        submit_only = values.get("submit_only")
        if submit_only is not None and submit_only.strip().lower() in {
            "1",
            "true",
            "yes",
        }:
            executor.submit_only = True
    if isinstance(executor, BenchmarkRunExecutor.Config):
        mode = values.get("mode")
        if mode and "mode" not in executor.runtime:
            executor.runtime["mode"] = mode


def _apply_native_machine_paths(
    target: NativeCheckout,
    local: object,
) -> None:
    """Fill machine paths onto a made native checkout."""
    repository = getattr(local, "repository", "")
    python = getattr(local, "python", "")
    executable = getattr(local, "executable", "")
    if repository:
        target.repository = Path(repository).expanduser().resolve()
    if python:
        target.python = Path(python).expanduser().resolve()
    if executable:
        target.executable = Path(executable).expanduser().resolve()


def _run(
    config: Evaluation.Config,
    *,
    run_id: str | None,
    output_dir: Path | None,
    local_runtime: Path | None = None,
) -> RunReceipt:
    """Run a configured evaluation and return its factual receipt."""
    eval_run = cast(Evaluation, config.make())
    if local_runtime is not None:
        apply_local_machine_paths(eval_run, load_local_runtime(local_runtime))
    return eval_run.run(run_id=run_id, output_dir=output_dir)


__all__ = ["main", "run_factory"]
