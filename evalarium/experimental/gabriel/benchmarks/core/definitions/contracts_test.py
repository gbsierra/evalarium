from pathlib import Path
from types import SimpleNamespace
from typing import cast

import json

import pytest

from evalarium.experimental.gabriel.evals.systemone_aircopbench.profile import (
    systemone_aircopbench_v1,
)
from evalarium.experimental.gabriel.benchmarks.core import (
    BenchmarkCase,
    BenchmarkCategory,
    BenchmarkDefinition,
    BenchmarkExecutionResult,
    BenchmarkSplit,
    CacheAsset,
    CaseEvaluationResult,
    CaseManifest,
    CaseSource,
    MetricDefinition,
    PanelDefinition,
    PanelRecipe,
    ProvenanceEntry,
    SubstrateReference,
    build_benchmark_report,
    load_benchmark,
    load_case_manifest,
    load_provenance_manifest,
    load_split_manifest,
    run_benchmark,
    verify_cache_asset,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    PanelEvaluator,
    PanelExecutor,
)
from evalarium.experimental.gabriel.campaigns.core.evidence import InputRef, RunReceipt
from evalarium.experimental.gabriel.campaigns.core.evidence.references import (
    FactoryReference,
)
from evalarium.experimental.gabriel.campaigns.core.prompts.profiles import (
    research_swarm_v1,
)
from evalarium.experimental.gabriel.evals.core import IntegrationBinding, TreatmentSpec
from evalarium.experimental.gabriel.evals.core.reporting import (
    ComparedEvaluation,
    build_comparison,
)


def test_factory_reference_requires_importable_reference_shape() -> None:
    FactoryReference(owner="priml", name="priml.example:factory")
    with pytest.raises(ValueError, match="module:attribute"):
        FactoryReference(owner="priml", name="priml.example.factory")


def test_benchmark_can_be_holistic() -> None:
    benchmark = BenchmarkDefinition(
        name="research-capability",
        objective="measure research capability",
        panels=(
            PanelDefinition(name="retrieval", objective="retrieve"),
            PanelDefinition(name="investigation", objective="investigate"),
        ),
    )
    assert benchmark.objective == "measure research capability"


def test_split_manifest_is_typed_and_preserves_protection_state(tmp_path: Path) -> None:
    path = tmp_path / "splits.json"
    path.write_text(
        '{"schema":"rekursiv.benchmark_splits.v1","splits":'
        '{"holdout":{"status":"pending_curator","protected":true,"target":3}}}',
        encoding="utf-8",
    )

    splits = load_split_manifest(path)

    assert splits == (
        BenchmarkSplit(
            name="holdout",
            status="pending_curator",
            protected=True,
            target=3,
        ),
    )


def test_case_manifest_preserves_stable_denominator(tmp_path: Path) -> None:
    path = tmp_path / "cases.json"
    path.write_text(
        '{"schema":"rekursiv.case_manifest.v1","name":"cases",'
        '"benchmark":"example","revision":"v1",'
        '"sources":[{"path":"tasks.jsonl","id_field":"task_id",'
        '"split":"development","expected_count":4}]}',
        encoding="utf-8",
    )

    manifest = load_case_manifest(path)

    assert manifest == CaseManifest(
        name="cases",
        benchmark="example",
        revision="v1",
        sources=(
            CaseSource(
                path="tasks.jsonl",
                id_field="task_id",
                split="development",
                expected_count=4,
            ),
        ),
    )
    assert manifest.expected_count("development") == 4


def test_case_manifest_preserves_provenance_references(tmp_path: Path) -> None:
    path = tmp_path / "cases.json"
    path.write_text(
        '{"schema":"rekursiv.case_manifest.v1","name":"cases",'
        '"benchmark":"example","revision":"v1",'
        '"provenance_refs":["source-a"],"sources":['
        '{"path":"tasks.jsonl","id_field":"task_id",'
        '"split":"development","expected_count":4,'
        '"provenance_refs":["source-a"]}]}',
        encoding="utf-8",
    )

    manifest = load_case_manifest(path)

    assert manifest.provenance_refs == ("source-a",)
    assert manifest.sources[0].provenance_refs == ("source-a",)


def test_panel_rejects_non_list_case_manifest_references(tmp_path: Path) -> None:

    path = tmp_path / "benchmark.json"
    path.write_text(
        json.dumps(
            {
                "schema": "rekursiv.benchmark.v1",
                "name": "invalid",
                "objective": "test",
                "panels": [
                    {
                        "name": "p",
                        "objective": "test",
                        "case_manifests": "manifest.json",
                    },
                ],
            },
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="case_manifests"):
        load_benchmark(path)


def test_benchmark_report_exposes_expected_and_observed_case_counts() -> None:
    benchmark = BenchmarkDefinition(
        name="report-test",
        objective="test reporting",
        panels=(PanelDefinition(name="panel", objective="test"),),
    )
    report = build_benchmark_report(
        benchmark,
        (
            CaseEvaluationResult(
                benchmark="report-test",
                panel="panel",
                case_id="case-1",
                split="development",
                status="complete",
            ),
        ),
        expected_cases=("case-1", "case-2"),
    )

    assert report.expected_cases == 2
    assert report.observed_cases == 1
    assert report.unavailable_cases == ("case-2",)
    assert not report.complete


def test_eval_can_combine_campaign_benchmark_and_inputs() -> None:
    evaluation = SimpleNamespace(
        name="substrate-treatment",
        objective="compare two campaign treatments",
        campaign="campaigns/example",
        benchmark="research-capability",
        inputs=(
            InputRef(
                name="clean-start",
                kind="checkpoint",
                source="inputs/craftax/v1",
            ),
        ),
        treatments=(
            SimpleNamespace(name="baseline"),
            SimpleNamespace(name="candidate"),
        ),
        primary_metric="score",
        higher_is_better=True,
    )
    report = build_comparison(
        cast(ComparedEvaluation, evaluation),
        (
            RunReceipt(
                campaign_id="substrate-treatment",
                run_id="a",
                status="complete",
                treatment="baseline",
                metrics={"score": 2},
            ),
            RunReceipt(
                campaign_id="substrate-treatment",
                run_id="b",
                status="complete",
                treatment="candidate",
                metrics={"score": 3},
            ),
        ),
    )
    assert report.winner == "candidate"


def test_treatment_and_prompt_profiles_are_configgle_factories() -> None:

    treatment = TreatmentSpec.Config()
    treatment.name = "bounded"
    treatment.description = "Bounded arm"
    integration = IntegrationBinding.Config()
    integration.name = "trackinizer.systemone"
    treatment.integrations = [integration]
    built = treatment.make()
    assert built.name == "bounded"
    assert built.integrations[0].name == "trackinizer.systemone"

    shared = research_swarm_v1().make()
    systemone = systemone_aircopbench_v1().make()
    assert len(systemone.blocks) > len(shared.blocks)
    assert tuple(block.id for block in systemone.blocks[:3]) == tuple(
        block.id for block in shared.blocks
    )
    assert systemone.blocks[3].id == "native_evidence"


def test_benchmark_loader_preserves_contract_metadata_and_rejects_unknown_fields(
    tmp_path: Path,
) -> None:

    raw = {
        "schema": "rekursiv.benchmark.v1",
        "name": "example-benchmark",
        "version": 0.1,
        "status": "experimental",
        "objective": "Measure the example",
        "panels": [{"name": "example", "objective": "Measure the example"}],
        "runner": "runner.py",
        "acquisition": "acquisition.json",
        "source_manifest": "manifest.json",
    }
    path = tmp_path / "benchmark.json"
    path.write_text(json.dumps(raw), encoding="utf-8")

    benchmark = load_benchmark(path)

    assert benchmark.schema == "rekursiv.benchmark.v1"
    assert benchmark.runner == "runner.py"
    assert benchmark.metadata["source_manifest"] == "manifest.json"

    path.write_text(json.dumps({**raw, "unknown": True}), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown benchmark fields"):
        load_benchmark(path)


def test_benchmark_loader_normalizes_panels_cases_metrics_and_suites(
    tmp_path: Path,
) -> None:

    path = tmp_path / "benchmark.json"
    path.write_text(
        json.dumps(
            {
                "schema": "rekursiv.benchmark.v1",
                "name": "holistic",
                "objective": "measure research capability",
                "panels": [
                    {
                        "name": "retrieval",
                        "objective": "retrieve evidence",
                        "substrate": {
                            "owner": "wesearch",
                            "name": "retrieval",
                            "revision": "source-v1",
                            "kind": "research_substrate",
                        },
                        "cases": [
                            {
                                "id": "retrieval-001",
                                "split": "validation",
                                "input": "corpus/item-001",
                            },
                        ],
                        "metrics": [
                            {"name": "recall", "direction": "higher_is_better"},
                        ],
                    },
                ],
                "suites": {
                    "smoke": {
                        "panels": ["retrieval"],
                        "cases": ["retrieval-001"],
                        "protected": False,
                    },
                },
            },
        ),
        encoding="utf-8",
    )

    benchmark = load_benchmark(path)

    assert benchmark.panels[0].substrate == SubstrateReference(
        owner="wesearch",
        name="retrieval",
        revision="source-v1",
        kind="research_substrate",
    )
    assert benchmark.panels[0].cases == (
        BenchmarkCase(
            case_id="retrieval-001",
            panel="retrieval",
            split="validation",
            input_ref="corpus/item-001",
        ),
    )
    assert benchmark.panels[0].metrics == (MetricDefinition(name="recall"),)
    assert benchmark.suites[0].name == "smoke"


def test_benchmark_loader_supports_categories_and_provenance(tmp_path: Path) -> None:

    (tmp_path / "provenance.json").write_text(
        json.dumps(
            {
                "schema": "rekursiv.provenance.v1",
                "name": "fixture-provenance",
                "entries": [
                    {
                        "id": "source-a",
                        "kind": "external_dataset",
                        "name": "Source A",
                        "uri": "https://example.test/source-a",
                    },
                    {
                        "id": "generated-a",
                        "kind": "synthetic",
                        "name": "Generated fixture",
                        "generator": "build.py",
                        "parents": ["source-a"],
                    },
                ],
            },
        ),
        encoding="utf-8",
    )
    path = tmp_path / "benchmark.json"
    path.write_text(
        json.dumps(
            {
                "schema": "rekursiv.benchmark.v1",
                "name": "categorized",
                "objective": "measure categorized research",
                "provenance_manifest": "provenance.json",
                "categories": [
                    {
                        "name": "research",
                        "objective": "research category",
                        "provenance_refs": ["source-a"],
                        "panels": [
                            {
                                "name": "source-a-panel",
                                "objective": "evaluate source a",
                                "substrates": [
                                    {
                                        "owner": "fixture",
                                        "name": "source-a",
                                        "kind": "paper_corpus",
                                        "provenance_refs": ["source-a"],
                                    },
                                ],
                                "provenance_refs": ["generated-a"],
                                "recipe": {
                                    "name": "source-a-recipe",
                                    "inputs": ["source-a"],
                                    "steps": ["normalize"],
                                    "output": "generated-a",
                                },
                            },
                        ],
                    },
                ],
            },
        ),
        encoding="utf-8",
    )

    benchmark = load_benchmark(path)

    assert benchmark.categories == (
        BenchmarkCategory(
            name="research",
            objective="research category",
            panels=(
                PanelDefinition(
                    name="source-a-panel",
                    objective="evaluate source a",
                    substrates=(
                        SubstrateReference(
                            owner="fixture",
                            name="source-a",
                            kind="paper_corpus",
                            provenance_refs=("source-a",),
                        ),
                    ),
                    recipe=PanelRecipe(
                        name="source-a-recipe",
                        inputs=("source-a",),
                        steps=("normalize",),
                        output="generated-a",
                    ),
                    provenance_refs=("generated-a",),
                    category="research",
                ),
            ),
            provenance_refs=("source-a",),
        ),
    )
    assert benchmark.panels[0].name == "source-a-panel"
    assert [entry.id for entry in benchmark.provenance] == ["source-a", "generated-a"]


def test_provenance_loader_rejects_invalid_digest(tmp_path: Path) -> None:

    path = tmp_path / "provenance.json"
    path.write_text(
        json.dumps(
            {
                "schema": "rekursiv.provenance.v1",
                "name": "invalid",
                "entries": [
                    {
                        "id": "source",
                        "kind": "external_dataset",
                        "name": "source",
                        "digest": "not-a-sha256",
                    },
                ],
            },
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="SHA-256"):
        load_provenance_manifest(path)


class _FixtureExecutor:
    def execute(
        self,
        *,
        panel: PanelDefinition,
        case: BenchmarkCase,
        candidate: dict[str, object],
        runtime: object,
    ) -> BenchmarkExecutionResult:
        del panel, case, runtime
        return BenchmarkExecutionResult(
            status="complete",
            output={"answer": candidate.get("answer", "")},
            provenance={"fixture": "deterministic"},
        )


class _FixtureEvaluator:
    def evaluate(
        self,
        *,
        panel: PanelDefinition,
        case: BenchmarkCase,
        execution: BenchmarkExecutionResult,
    ) -> CaseEvaluationResult:
        return CaseEvaluationResult(
            benchmark="fixture-benchmark",
            panel=panel.identity,
            case_id=case.case_id,
            split=case.split,
            status="complete",
            metrics={
                "score": 1.0
                if cast(dict[str, object], execution.output)["answer"] == "expected"
                else 0.0,
            },
        )


def test_benchmark_runner_is_adapter_driven_and_reports_valid_cases() -> None:
    panel = PanelDefinition(
        name="retrieval",
        objective="retrieve evidence",
        cases=(
            BenchmarkCase(case_id="case-1", panel="retrieval"),
            BenchmarkCase(case_id="case-2", panel="retrieval"),
        ),
    )
    definition = BenchmarkDefinition(
        name="fixture-benchmark",
        objective="test the reusable benchmark boundary",
        panels=(panel,),
    )

    run = run_benchmark(
        definition,
        executors=cast(dict[str, PanelExecutor], {"retrieval": _FixtureExecutor()}),  # ty: ignore[disjoint-cast] -- Test fixture implements the executor protocol dynamically.
        evaluators=cast(dict[str, PanelEvaluator], {"retrieval": _FixtureEvaluator()}),
        candidate={"answer": "expected"},
    )

    assert run.report.complete is True
    assert run.report.panels[0].metrics["score"] == {"mean": 1.0, "count": 2}


def test_benchmark_runner_preserves_missing_adapter_as_invalid_case() -> None:
    panel = PanelDefinition(
        name="retrieval",
        objective="retrieve evidence",
        cases=(BenchmarkCase(case_id="case-1", panel="retrieval"),),
    )
    definition = BenchmarkDefinition(
        name="incomplete-benchmark",
        objective="show explicit unavailability",
        panels=(panel,),
    )

    run = run_benchmark(definition, executors={}, evaluators={})

    assert run.report.complete is False
    assert run.results[0].validity == "invalid"
    assert run.report.panels[0].invalid_cases == 1


def test_benchmark_runner_uses_qualified_panel_identity_and_reports_provenance() -> (
    None
):
    panel = PanelDefinition(
        name="shared-name",
        category="investigation",
        objective="evaluate a source-backed panel",
        provenance_refs=("source-a",),
        cases=(BenchmarkCase(case_id="case-1", panel="shared-name"),),
    )
    definition = BenchmarkDefinition(
        name="qualified-benchmark",
        objective="test qualified panel ownership",
        panels=(panel,),
        provenance=(
            ProvenanceEntry(
                id="source-a",
                kind="external_dataset",
                name="Source A",
            ),
        ),
    )

    run = run_benchmark(
        definition,
        executors=cast(  # ty: ignore[disjoint-cast] -- Test fixture implements the executor protocol dynamically.
            dict[str, PanelExecutor],
            {"investigation/shared-name": _FixtureExecutor()},
        ),
        evaluators=cast(
            dict[str, PanelEvaluator],
            {"investigation/shared-name": _FixtureEvaluator()},
        ),
        candidate={"answer": "expected"},
    )

    assert run.report.panels[0].panel == "investigation/shared-name"
    assert run.report.panels[0].provenance_refs == ("source-a",)


def test_benchmark_runner_uses_lazy_case_provider() -> None:
    panel = PanelDefinition(
        name="retrieval",
        objective="retrieve evidence",
        case_manifests=("cases.json",),
    )
    definition = BenchmarkDefinition(
        name="provider-benchmark",
        objective="materialize cases at execution time",
        panels=(panel,),
    )

    class Provider:
        def cases(self, *, panel: PanelDefinition, runtime: object):
            del panel, runtime
            return (BenchmarkCase(case_id="provided-1", panel="retrieval"),)

    run = run_benchmark(
        definition,
        executors=cast(dict[str, PanelExecutor], {"retrieval": _FixtureExecutor()}),  # ty: ignore[disjoint-cast] -- Test fixture implements the executor protocol dynamically.
        evaluators=cast(dict[str, PanelEvaluator], {"retrieval": _FixtureEvaluator()}),
        case_providers={"retrieval": Provider()},
        candidate={"answer": "expected"},
    )

    assert run.results[0].case_id == "provided-1"
    assert run.report.complete is True


def test_benchmark_identity_requires_repo_and_topic_pair() -> None:
    definition = BenchmarkDefinition(
        name="trackinizer-memory",
        objective="test identity",
        repo="trackinizer",
        topic="long_horizon_memory",
        panels=(PanelDefinition(name="memory", objective="test identity"),),
    )
    assert definition.repo == "trackinizer"
    assert definition.topic == "long_horizon_memory"

    with pytest.raises(ValueError, match="repo and topic"):
        BenchmarkDefinition(
            name="incomplete-identity",
            objective="test identity",
            repo="trackinizer",
            panels=(PanelDefinition(name="memory", objective="test identity"),),
        )


def test_benchmark_loader_reads_repo_and_topic_identity(tmp_path: Path) -> None:

    path = tmp_path / "benchmark.json"
    path.write_text(
        json.dumps(
            {
                "schema": "rekursiv.benchmark.v1",
                "name": "trackinizer-memory",
                "repo": "trackinizer",
                "topic": "long_horizon_memory",
                "objective": "test identity loading",
                    "panels": [{"name": "memory", "objective": "test identity"}],
            },
        ),
        encoding="utf-8",
    )

    definition = load_benchmark(path)
    assert definition.repo == "trackinizer"
    assert definition.topic == "long_horizon_memory"


def test_cache_asset_verification_is_explicit_and_does_not_download(
    tmp_path: Path,
) -> None:
    asset_path = tmp_path / "panel.json"
    asset_path.write_text("{}\n", encoding="utf-8")

    available = verify_cache_asset(
        CacheAsset(name="panel", path=asset_path, expected_bytes=3),
    )
    missing = verify_cache_asset(
        CacheAsset(name="missing", path=tmp_path / "missing.json"),
    )
    mismatch = verify_cache_asset(
        CacheAsset(name="wrong", path=asset_path, expected_bytes=99),
    )

    assert available.status == "available"
    assert missing.status == "missing"
    assert mismatch.status == "mismatch"


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
