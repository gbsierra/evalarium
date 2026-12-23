"""Contract tests for the native Configgle + Treekle cutover."""

from __future__ import annotations

from pathlib import Path
from typing import Final

import json

from configgle import Fig

from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    CaseEvaluationResult,
    ProvenanceRecord,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.predictions import (
    RawPredictionRecord,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.resources import (
    PhaseCost,
    ResourcePhases,
)
from evalarium.experimental.gabriel.campaigns.core.definition import (
    TrackinizerTarget,
    load_local_runtime,
)
from evalarium.experimental.gabriel.campaigns.core.evidence.receipts import (
    RunReceipt,
    load_receipts,
)
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.executors import (
    KnowOpNativeExecutor,
)
from evalarium.experimental.gabriel.evals.core.adapters.trackinizer import (
    build_trackinizer_lifecycle,
)
from evalarium.experimental.gabriel.evals.graph_contamination import (
    experiments as gc_exp,
)
from evalarium.experimental.gabriel.evals.long_horizon_memory import (
    experiments as lhm_exp,
)
from evalarium.experimental.gabriel.evals.systemone_aircopbench import (
    experiments as sys1_exp,
)
from evalarium.experimental.gabriel.validation.repository import (
    validate_configgle_factories,
)


_CWD: Final[Path] = Path(__file__).resolve().parent

REPO_ROOT = _CWD.parents[3]


def test_all_configgle_factories_validate() -> None:
    results = validate_configgle_factories(REPO_ROOT)
    assert len(results) >= 13
    failures = [item for item in results if not item.valid]
    assert not failures, f"Invalid factories: {failures}"


def test_native_executor_configs_construct() -> None:
    KnowOpNativeExecutor.Config().make()

    target_cfg = TrackinizerTarget.Config()
    target_cfg.name = "test"
    target_cfg.command = ("trackinizer",)
    target_cfg.database_args = ("--engine", "pglite")
    target_cfg.final_export = True
    adapter = build_trackinizer_lifecycle(target_cfg.make())
    assert adapter.final_export is True


def test_sagent_model_only_set_where_used() -> None:
    assert gc_exp.baseline().make().runtime.sagent.model_provider == "openai-sub"
    assert gc_exp.baseline().make().runtime.sagent.model == "luna-6.0"
    assert lhm_exp.no_memory().make().runtime.sagent.model_provider == "openai-sub"
    assert lhm_exp.no_memory().make().runtime.sagent.model == "luna-6.0"
    assert sys1_exp.baseline().make().runtime.sagent.model_provider is None
    assert sys1_exp.baseline().make().runtime.sagent.model is None


def test_graph_contamination_udiff_is_clean() -> None:
    diff = gc_exp.baseline().udiff(gc_exp.dp_bounded_influence(), mode="fields")
    assert "dp-bounded-influence" in diff
    assert "bounded" in diff


def test_treekle_untagged_roundtrip_on_records(tmp_path: Path) -> None:
    receipt = RunReceipt(
        campaign_id="c1",
        run_id="r1",
        status="complete",
        metrics={"primary_score": 0.9},
    )
    payload = receipt.as_dict()
    assert "py/object" not in payload
    assert "failure_reason" in payload
    receipt.write(tmp_path / "r1.json")
    loaded = load_receipts(tmp_path)
    assert len(loaded) == 1
    assert loaded[0].metrics["primary_score"] == 0.9

    pred = RawPredictionRecord(
        panel="p",
        case_id="c",
        cluster_id="cl",
        split="dev",
        treatment="t",
        attempt_id="a1",
        output={"answer": 42},
        retrieved_ids=("d1", "d2"),
    )
    pred_dict = pred.as_dict()
    assert "py/object" not in pred_dict
    assert RawPredictionRecord.from_dict(pred_dict).retrieved_ids == ("d1", "d2")

    phases = ResourcePhases(ingest=PhaseCost(tokens_in=10, usd=0.01))
    phases_dict = phases.as_dict()
    assert "py/object" not in phases_dict
    assert "extra" not in phases_dict

    prov = ProvenanceRecord(sources={"s": "1"})
    assert "py/object" not in prov.as_dict()

    res = CaseEvaluationResult(
        benchmark="b",
        panel="p",
        case_id="c",
        split="dev",
        status="complete",
    )
    assert "py/object" not in res.as_dict()


def test_load_local_runtime_safe_treekle(tmp_path: Path) -> None:
    local_file = tmp_path / "runtime.local.json"
    scratch_dir = str(tmp_path / "scratch")
    local_file.write_text(
        json.dumps(
            {
                "KNOWOP_HOST": "my-host",
                "SCRATCH_DIR": scratch_dir,
                "EXTRA_KEY": "hello",
            },
        ),
        encoding="utf-8",
    )
    data = load_local_runtime(local_file)
    assert data.knowop.host == "my-host"
    assert data.scratch_dir == scratch_dir
    assert data.values["EXTRA_KEY"] == "hello"


def test_campaign_eval_renders_prompt_and_hashes_inputs(tmp_path: Path) -> None:
    cfg = sys1_exp.systemone()
    cfg.output_dir = tmp_path
    receipt = cfg.make().run(run_id="parity-1")
    assert "prompt_sha256" in receipt.provenance
    prompt_sha256 = receipt.provenance["prompt_sha256"]
    prompt_sources = receipt.provenance["prompt_sources"]
    assert isinstance(prompt_sha256, str)
    assert isinstance(prompt_sources, (list, tuple))
    assert len(prompt_sha256) == 64
    assert len(prompt_sources) >= 2
    assert receipt.input_digests
    assert all(len(digest) == 64 for digest in receipt.input_digests.values())


_LIFECYCLE_EVENTS: list[str] = []


class FakeLifecycle:
    """Module-level lifecycle fake so treekle can serialize its import path."""

    class Config(Fig["FakeLifecycle"]):
        pass

    def __init__(self, config: Config) -> None:
        self.config = config

    def preflight(self) -> None:
        _LIFECYCLE_EVENTS.append("preflight")

    def prepare(self) -> None:
        _LIFECYCLE_EVENTS.append("prepare")

    def restore(self) -> None:
        _LIFECYCLE_EVENTS.append("restore")

    def inspect(self) -> None:
        _LIFECYCLE_EVENTS.append("inspect")

    def collect_artifacts(self) -> None:
        _LIFECYCLE_EVENTS.append("collect_artifacts")


def test_campaign_eval_runs_injected_lifecycle_phases_in_order(tmp_path: Path) -> None:
    _LIFECYCLE_EVENTS.clear()
    cfg = sys1_exp.baseline()
    cfg.output_dir = tmp_path
    cfg.lifecycle = FakeLifecycle.Config()
    cfg.lifecycle_phases = (
        "preflight",
        "prepare",
        "restore",
        "inspect",
        "collect_artifacts",
    )
    cfg.make().run(run_id="lifecycle-1")
    assert _LIFECYCLE_EVENTS == [
        "preflight",
        "prepare",
        "restore",
        "inspect",
        "collect_artifacts",
    ]


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
