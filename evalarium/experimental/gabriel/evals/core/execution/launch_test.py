from __future__ import annotations

from typing import TYPE_CHECKING

import json

from configgle import Fig, InlineConfig
from treekle import PlainTree, json_loads

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.evals.core.evidence.receipts import RunReceipt
from evalarium.experimental.gabriel.evals.core.execution import launch
from evalarium.experimental.gabriel.evals.core.execution.evaluation import Evaluation
from evalarium.experimental.gabriel.evals.core.execution.launch import (
    apply_local_machine_paths,
    evaluation_from_factory,
    main,
    run_factory,
)
from evalarium.experimental.gabriel.evals.core.execution.results import (
    ExecutionResult,
)
from evalarium.experimental.gabriel.shared.runtime import (
    EvaluationRuntime,
    KnowOpSession,
    NativeCheckout,
    TrackinizerGraph,
    load_local_runtime,
)


if TYPE_CHECKING:
    from pathlib import Path


_HERE = "evalarium.experimental.gabriel.evals.core.execution.launch_test"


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
        prepared_run: object | None = None,
    ) -> ExecutionResult:
        """Return a configured result without invoking native tools."""
        del prepared_run
        return ExecutionResult(
            status=self.status,
            diagnostics={"note": self.note, "evaluation": eval_run.name},
            run_id=run_id,
        )


def evaluation() -> Evaluation.Config:
    """Return a runnable evaluation that executes nothing."""
    config = Evaluation.Config()
    config.name = "eval"
    config.campaigns["c"] = Campaign.Config(name="c")
    config.executor = NoOpExecutor.Config()
    return config


def other_evaluation() -> Evaluation.Config:
    """Return ``evaluation`` with a different docstring."""
    config = evaluation()
    config.doc = "Measure again."
    return config


def hosted_evaluation() -> Evaluation.Config:
    """Return ``evaluation`` with a KnowOp profile and no machine host."""
    config = evaluation()
    knowop = KnowOpSession.Config()
    knowop.profile = "p"
    runtime = EvaluationRuntime.Config()
    runtime.knowop = knowop
    config.runtime = runtime
    return config


def unmanaged_runtime() -> Evaluation.Config:
    """Return an evaluation whose runtime is not a ``EvaluationRuntime.Config``."""
    config = evaluation()
    config.runtime = InlineConfig(_binding)
    return config


def _binding() -> EvaluationRuntime:
    return EvaluationRuntime.Config().make()


def not_an_evaluation() -> KnowOpSession.Config:
    """Return a config of the wrong kind."""
    return KnowOpSession.Config()


def native_evaluation() -> Evaluation.Config:
    """Return an evaluation with native runtimes and a named target."""
    config = evaluation()
    runtime = EvaluationRuntime.Config()
    for owner in ("knowop", "sagent", "priml", "baseline"):
        native = NativeCheckout.Config()
        native.owner = owner
        native.revision = "declared"
        runtime.native_runtimes[owner] = native
    config.runtime = runtime
    target = TrackinizerGraph.Config()
    target.name = "baseline"
    runtime.trackinizer.graph = target
    return config


def test_a_factory_runs_and_reports(tmp_path: Path) -> None:
    receipt = run_factory(
        f"{_HERE}.evaluation",
        overrides=("doc=Changed.",),
        output_dir=tmp_path,
        run_id="r",
    )

    assert (receipt.status, receipt.run_id, receipt.eval_id) == (
        "complete",
        "r",
        "eval",
    )
    written = json_loads((tmp_path / "r.json").read_text(), dict[str, PlainTree])
    assert written["run_id"] == "r"
    assert not (tmp_path / "report.json").exists()
    assert "config" not in receipt.provenance
    assert isinstance(receipt.provenance["resolved_config_sha256"], str)


def test_a_run_without_an_output_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)

    receipt = run_factory(f"{_HERE}.evaluation", run_id="r")

    assert receipt.status == "complete"
    assert list(tmp_path.iterdir()) == []


def test_local_runtime_host_joins_the_runtime(tmp_path: Path) -> None:
    local = tmp_path / "runtime.local.json"
    local.write_text(
        json.dumps({"knowop": {"host": "h"}, "values": {"extra": "x"}}),
        encoding="utf-8",
    )
    made = Evaluation(evaluation())

    apply_local_machine_paths(made, load_local_runtime(local))

    assert made.runtime.knowop.host == "h"


def test_a_local_runtime_without_a_host_leaves_the_host_empty(tmp_path: Path) -> None:
    local = tmp_path / "runtime.local.json"
    local.write_text(json.dumps({"values": {"extra": "x"}}), encoding="utf-8")
    made = Evaluation(hosted_evaluation())

    apply_local_machine_paths(made, load_local_runtime(local))

    assert made.runtime.knowop.host == ""
    assert made.runtime.knowop.profile == "p"


def test_local_runtime_profile_joins_an_empty_runtime(tmp_path: Path) -> None:
    local = tmp_path / "runtime.local.json"
    local.write_text(
        json.dumps({"knowop": {"profile": "127.0.0.1-8790"}}),
        encoding="utf-8",
    )
    made = Evaluation(evaluation())

    apply_local_machine_paths(made, load_local_runtime(local))

    assert made.runtime.knowop.profile == "127.0.0.1-8790"


def test_a_filled_profile_is_kept_over_the_local_profile(tmp_path: Path) -> None:
    local = tmp_path / "runtime.local.json"
    local.write_text(
        json.dumps({"knowop": {"profile": "127.0.0.1-8790"}}),
        encoding="utf-8",
    )
    made = Evaluation(hosted_evaluation())

    apply_local_machine_paths(made, load_local_runtime(local))

    assert made.runtime.knowop.profile == "p"


def test_local_runtime_profile_joins_the_printed_config(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    local = tmp_path / "runtime.local.json"
    local.write_text(
        json.dumps({"knowop": {"profile": "127.0.0.1-8790"}}),
        encoding="utf-8",
    )

    status = main(
        [
            f"{_HERE}.evaluation",
            "--print-only",
            "--local-runtime",
            str(local),
        ],
    )

    printed = capsys.readouterr().out
    assert status == 0
    assert "127.0.0.1-8790" in printed


def test_a_filled_host_is_kept_over_the_local_host(tmp_path: Path) -> None:
    local = tmp_path / "runtime.local.json"
    local.write_text(json.dumps({"knowop": {"host": "h"}}), encoding="utf-8")
    made = Evaluation(hosted_evaluation())
    made.runtime.knowop.host = "preset"

    apply_local_machine_paths(made, load_local_runtime(local))

    assert made.runtime.knowop.host == "preset"


def test_local_runtime_values_skip_an_unmanaged_runtime(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    local = tmp_path / "runtime.local.json"
    local.write_text(json.dumps({"knowop": {"host": "h"}}), encoding="utf-8")

    main([f"{_HERE}.unmanaged_runtime", "--local-runtime", str(local), "--print-only"])

    assert "'h'" not in capsys.readouterr().out


def test_the_cli_diffs_two_factories(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        main([f"{_HERE}.evaluation", "--diff-with", f"{_HERE}.other_evaluation"]) == 0
    )

    printed = capsys.readouterr().out
    assert "doc" in printed
    assert "Measure again." in printed
    assert "Return a runnable" in printed


def test_the_cli_help_shows_the_module_doc_and_override_syntax(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exited:
        main(["--help"])

    assert exited.value.code == 0
    printed = capsys.readouterr().out
    assert "Examples:" in printed
    assert "--override PATH=VALUE" in printed


def test_the_cli_help_survives_a_missing_module_doc(
    capsys: pytest.CaptureFixture[str],
) -> None:
    original = launch.__doc__
    launch.__doc__ = None  # pyrefly: ignore[bad-assignment] -- CLI help falls back when a module has no docstring.
    try:
        with pytest.raises(SystemExit) as exited:
            main(["--help"])
        assert exited.value.code == 0
        printed = capsys.readouterr().out
        assert "XXXX" not in printed
        assert "--override PATH=VALUE" in printed
    finally:
        launch.__doc__ = original


def test_a_factory_reads_its_local_runtime(tmp_path: Path) -> None:
    local = tmp_path / "runtime.local.json"
    local.write_text(json.dumps({"values": {"extra": "x"}}), encoding="utf-8")

    receipt = run_factory(f"{_HERE}.evaluation", local_runtime=local, run_id="r")
    baseline = run_factory(f"{_HERE}.evaluation", run_id="baseline")

    assert "config" not in receipt.provenance
    assert (
        receipt.provenance["resolved_config_sha256"]
        == baseline.provenance["resolved_config_sha256"]
    )


def test_a_factory_does_not_interpret_earlier_runs(tmp_path: Path) -> None:
    for name, run_id, score in (("a", "old", 2.0), ("z", "r", 10.0)):
        RunReceipt(
            campaign_id="eval",
            eval_id="eval",
            run_id=run_id,
            status="complete",
            metrics={"primary_score": score},
        ).write(tmp_path / f"{name}.json")

    run_factory(f"{_HERE}.evaluation", output_dir=tmp_path, run_id="r")

    assert not (tmp_path / "report.json").exists()


def test_the_cli_prints_a_catalog_factory_with_overrides(
    capsys: pytest.CaptureFixture[str],
) -> None:
    factory = (
        "evalarium.experimental.gabriel.evals.catalog."
        "systemone_aircopbench.experiments.baseline"
    )
    status = main(
        [
            factory,
            "--print-only",
            "--override",
            "runtime.budget.max_cost_usd=2.5",
        ],
    )

    printed = capsys.readouterr().out
    assert status == 0
    assert "systemone_aircopbench.baseline" in printed
    assert "2.5" in printed


def test_the_cli_runs_a_factory(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    status = main(
        [
            f"{_HERE}.evaluation",
            "--output-dir",
            str(tmp_path),
            "--run-id",
            "r",
            "--override",
            "doc=Changed.",
        ],
    )

    assert status == 0
    assert capsys.readouterr().out == "complete: eval=eval run_id=r\n"
    written = json_loads((tmp_path / "r.json").read_text(), dict[str, PlainTree])
    provenance = written["provenance"]
    assert isinstance(provenance, dict)
    assert "config" not in provenance
    assert isinstance(provenance["resolved_config_sha256"], str)


def test_launch_stamps_a_blank_factory_identity() -> None:
    config = evaluation_from_factory(
        "evalarium.experimental.gabriel.evals.catalog."
        "wesearch_example.experiments.oscillator",
    )
    assert config.name == "wesearch_example.oscillator"
    assert config.doc == (
        "Campaign layer: Oscillator hillclimb with WeSearch available."
    )


def test_a_factory_must_build_an_evaluation() -> None:
    with pytest.raises(
        TypeError,
        match=r"returned KnowOpSession\.Config, expected Evaluation\.Config",
    ):
        run_factory(f"{_HERE}.not_an_evaluation")


def test_a_local_scratch_dir_becomes_the_output_dir(tmp_path: Path) -> None:
    scratch = tmp_path / "scratch"
    local = tmp_path / "runtime.local.json"
    local.write_text(json.dumps({"scratch_dir": str(scratch)}), encoding="utf-8")

    receipt = run_factory(
        f"{_HERE}.evaluation",
        local_runtime=local,
        run_id="r",
    )

    assert receipt.run_id == "r"
    assert (scratch / "r.json").is_file()


def test_local_runtime_overlays_native_and_target_paths(tmp_path: Path) -> None:
    knowop_repo = tmp_path / "knowop"
    sagent_python = tmp_path / "sagent-python"
    priml_exec = tmp_path / "priml-bin"
    trackinizer_repo = tmp_path / "trackinizer"
    local = tmp_path / "runtime.local.json"
    local.write_text(
        json.dumps(
            {
                "knowop": {
                    "repository": str(knowop_repo),
                    "python": str(tmp_path / "knowop-python"),
                    "executable": str(tmp_path / "knowop-bin"),
                    "revision": "knowop-rev",
                    "host": "gpu",
                },
                "sagent": {
                    "repository": str(tmp_path / "sagent"),
                    "python": str(sagent_python),
                    "executable": str(tmp_path / "sagent-bin"),
                    "revision": "sagent-rev",
                },
                "priml": {
                    "repository": str(tmp_path / "priml"),
                    "python": str(tmp_path / "priml-python"),
                    "executable": str(priml_exec),
                    "revision": "priml-rev",
                },
                "trackinizer": {
                    "baseline": {
                        "repository": str(trackinizer_repo),
                        "python": str(tmp_path / "trackinizer-python"),
                        "executable": str(tmp_path / "trackinizer-bin"),
                        "revision": "trackinizer-rev",
                    },
                },
            },
        ),
        encoding="utf-8",
    )

    config = native_evaluation()
    launch._apply_local_runtime(config, load_local_runtime(local))
    made = Evaluation(config)
    apply_local_machine_paths(made, load_local_runtime(local))

    knowop = made.runtime.native_runtimes["knowop"]
    sagent = made.runtime.native_runtimes["sagent"]
    priml = made.runtime.native_runtimes["priml"]
    target = made.runtime.trackinizer.graph
    assert knowop.repository == knowop_repo.resolve()
    assert sagent.python == sagent_python.resolve()
    assert priml.executable == priml_exec.resolve()
    assert knowop.revision == "knowop-rev"
    assert sagent.revision == "sagent-rev"
    assert priml.revision == "priml-rev"
    assert target is not None
    assert target.repository == trackinizer_repo.resolve()
    assert target.revision == "trackinizer-rev"
    assert made.runtime.knowop.host == "gpu"


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
