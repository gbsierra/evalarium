r"""Launch a Configgle-based campaign/eval factory with CLI overrides.

Resolves the factory with ``configgle.launch.resolve_config``, applies
overrides with ``configgle.apply_overrides``, runs it, and writes a
``rekursiv.run_receipt.v1`` receipt (its provenance holds the config) and a
comparison report.

Examples:
  python -m evalarium.experimental.gabriel.campaigns.core.execution.runtime \
      evalarium.experimental.gabriel.evals.systemone_aircopbench.experiments.systemone \
      --override budget.max_cost_usd=2.0 --output-dir /opt/scratch/runs/pilot-out

"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, cast

import argparse

from configgle import apply_overrides
from configgle.launch import resolve_config

from evalarium.experimental.gabriel.campaigns.core.definition.local import (
    LocalRuntimeData,
    load_local_runtime,
)
from evalarium.experimental.gabriel.campaigns.core.definition.runtime_config import (
    KnowOpRuntime,
    NativeRuntimeTarget,
    RuntimeBinding,
    TrackinizerTarget,
)
from evalarium.experimental.gabriel.campaigns.core.evidence.receipts import (
    RunReceipt,
    load_receipts,
    merge_receipts,
)
from evalarium.experimental.gabriel.evals.core import Evaluation
from evalarium.experimental.gabriel.evals.core.reporting import (
    build_comparison,
    write_comparison,
)


if TYPE_CHECKING:
    from collections.abc import Sequence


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
      local_runtime: A ``runtime.local.json`` whose values join the runtime's.
      output_dir: Where receipts and the comparison report go.
      run_id: The run's id; generated when not given.

    Returns:
      receipt: The run's receipt.

    """
    config = _configure(
        factory_path,
        overrides=overrides,
        local_runtime=local_runtime,
        output_dir=output_dir,
    )
    return _run(config, run_id=run_id)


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
    config = _configure(
        flags.config,
        overrides=flags.override,
        local_runtime=flags.local_runtime,
        output_dir=flags.output_dir,
    )
    if flags.diff_with is not None:
        text = config.udiff(_evaluation(flags.diff_with), mode="fields")
    elif flags.print_only:
        text = config.pformat()
    else:
        receipt = _run(config, run_id=flags.run_id)
        text = (
            f"{receipt.status}: eval={receipt.eval_id} "
            f"treatment={receipt.treatment} run_id={receipt.run_id}"
        )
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
        help="Directory to write RunReceipt JSON and report.json.",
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


def _configure(
    factory_path: str,
    *,
    overrides: Sequence[str],
    local_runtime: Path | None,
    output_dir: Path | None,
) -> Evaluation.Config:
    """Resolve a factory and apply overrides, local runtime values, and output."""
    config = _evaluation(factory_path)
    apply_overrides(config, list(overrides))
    if local_runtime is not None:
        local = load_local_runtime(local_runtime)
        if isinstance(config.runtime, RuntimeBinding.Config):
            _apply_local_runtime(config, local)
    if output_dir is not None:
        config.output_dir = output_dir.expanduser().resolve()
    return config


def _apply_local_runtime(
    config: Evaluation.Config,
    local: LocalRuntimeData,
) -> None:
    """Apply one operator manifest to the typed evaluation configuration."""
    runtime = config.runtime
    if not isinstance(runtime, RuntimeBinding.Config):
        return

    runtime.values.update(local.values)
    if local.scratch_dir and config.output_dir is None:
        config.output_dir = Path(local.scratch_dir).expanduser().resolve()

    if local.knowop.host and isinstance(
        runtime.knowop,
        KnowOpRuntime.Config,
    ):
        runtime.knowop.host = local.knowop.host

    for owner, target in (
        ("knowop", local.knowop),
        ("sagent", local.sagent),
        ("priml", local.priml),
    ):
        if target.repository:
            runtime.values[f"{owner}_repo"] = target.repository
        if target.python:
            runtime.values[f"{owner}_python"] = target.python
        if target.executable:
            runtime.values[f"{owner}_executable"] = target.executable
        if target.revision:
            runtime.values[f"{owner}_revision"] = target.revision

        native = runtime.native_runtimes.get(owner)
        if isinstance(native, NativeRuntimeTarget.Config):
            _apply_native_target_paths(native, target)

    for name, target in local.trackinizer.items():
        runtime.values[f"trackinizer_{name}_repo"] = target.repository
        native = runtime.native_runtimes.get(name)
        if isinstance(native, NativeRuntimeTarget.Config):
            _apply_native_target_paths(native, target)
        trackinizer = runtime.targets.get(name)
        if isinstance(trackinizer, TrackinizerTarget.Config):
            if target.repository:
                trackinizer.repository = Path(target.repository).expanduser().resolve()
            if target.revision:
                trackinizer.revision = target.revision


def _apply_native_target_paths(
    target: NativeRuntimeTarget.Config,
    local: object,
) -> None:
    """Overlay local path fields on an already-declared native target."""
    repository = getattr(local, "repository", "")
    python = getattr(local, "python", "")
    executable = getattr(local, "executable", "")
    revision = getattr(local, "revision", "")
    if repository:
        target.repository = Path(repository).expanduser().resolve()
    if python:
        target.python = Path(python).expanduser().resolve()
    if executable:
        target.executable = Path(executable).expanduser().resolve()
    if revision:
        target.revision = revision


def _run(config: Evaluation.Config, *, run_id: str | None) -> RunReceipt:
    """Run a configured evaluation, then refresh its output's comparison report."""
    eval_run = config.make()
    receipt = eval_run.run(run_id=run_id)
    if config.output_dir is not None:
        receipts = merge_receipts(load_receipts(config.output_dir), (receipt,))
        write_comparison(
            build_comparison(eval_run, receipts),
            config.output_dir / "report.json",
        )
    return receipt


__all__ = ["main", "run_factory"]
