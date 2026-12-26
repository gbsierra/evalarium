from pathlib import Path
from typing import cast

import json

import pytest

from evalarium.experimental.gabriel.benchmarks.core import (
    BenchmarkCase,
    BenchmarkCategory,
    BenchmarkExecutionResult,
    CaseEvaluationResult,
    CaseManifest,
    CaseSource,
    MetricDefinition,
    PanelDefinition,
    ProvenanceEntry,
    ResolvedBenchmark,
    SubstrateReference,
    build_benchmark_report,
    load_benchmark,
    load_case_manifest,
    load_provenance_manifest,
    run_benchmark,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    PanelEvaluator,
    PanelExecutor,
)
from evalarium.experimental.gabriel.evals.catalog.systemone_aircopbench.experiments import (
    baseline,
)
from evalarium.experimental.gabriel.evals.core import IntegrationBinding
from evalarium.experimental.gabriel.evals.core.evidence import RunReceipt
from evalarium.experimental.gabriel.evals.core.reporting.comparison import (
    build_comparison,
)


def test_benchmark_can_be_holistic() -> None:
    benchmark = ResolvedBenchmark(
        name="research-capability",
        objective="measure research capability",
        panels=(
            PanelDefinition(name="retrieval", objective="retrieve"),
            PanelDefinition(name="investigation", objective="investigate"),
        ),
    )
    assert benchmark.objective == "measure research capability"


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
    benchmark = ResolvedBenchmark(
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
        expected_cases=("panel::case-1", "panel::case-2"),
    )

    assert report.expected_cases == 2
    assert report.observed_cases == 1
    assert report.unavailable_cases == ("panel::case-2",)
    assert not report.complete


def test_eval_can_combine_campaign_benchmark_and_inputs() -> None:
    report = build_comparison(
        (
            RunReceipt(
                campaign_id="substrate-comparison",
                run_id="a",
                status="complete",
                eval_id="baseline",
                metrics={"score": 2},
            ),
            RunReceipt(
                campaign_id="substrate-comparison",
                run_id="b",
                status="complete",
                eval_id="candidate",
                metrics={"score": 3},
            ),
        ),
        metric="score",
        higher_is_better=True,
        evaluations=("baseline", "candidate"),
    )
    assert report.winner == "candidate"


def test_integration_and_prompts_are_configgle_factories() -> None:
    integration = IntegrationBinding.Config()
    integration.name = "trackinizer.systemone"
    built = integration.make()
    assert built.name == "trackinizer.systemone"

    prompt = baseline().prompt
    assert prompt is not None
    baseline_prompt = prompt.make()
    assert [block.path.name for block in baseline_prompt.blocks[:5]] == [
        "recursive_swarm.md",
        "execution_coordination.md",
        "deadline.md",
        "native_evidence.md",
        "campaign.md",
    ]


def test_benchmark_loader_preserves_contract_metadata_and_rejects_unknown_fields(
    tmp_path: Path,
) -> None:

    raw = {
        "name": "example-benchmark",
        "version": "0.1",
        "status": "experimental",
        "objective": "Measure the example",
        "panels": [{"name": "example", "objective": "Measure the example"}],
        "runner": "runner.py",
        "acquisition": "acquisition.json",
    }
    path = tmp_path / "benchmark.json"
    path.write_text(json.dumps(raw), encoding="utf-8")

    benchmark = load_benchmark(path)

    assert benchmark.schema == "rekursiv.benchmark.v1"
    assert benchmark.runner == "runner.py"
    assert benchmark.version == "0.1"

    path.write_text(json.dumps({**raw, "unknown": True}), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown field"):
        load_benchmark(path)


def test_benchmark_loader_reads_panel_cases_and_metrics(tmp_path: Path) -> None:

    path = tmp_path / "benchmark.json"
    path.write_text(
        json.dumps(
            {
                "name": "holistic",
                "objective": "measure research capability",
                "panels": [
                    {
                        "name": "retrieval",
                        "objective": "retrieve evidence",
                        "substrates": [
                            {
                                "owner": "wesearch",
                                "name": "retrieval",
                                "revision": "source-v1",
                                "kind": "research_substrate",
                            },
                        ],
                        "cases": [
                            {
                                "case_id": "retrieval-001",
                                "split": "validation",
                                "input_ref": "corpus/item-001",
                            },
                        ],
                        "metrics": [
                            {"name": "recall", "direction": "higher_is_better"},
                        ],
                    },
                ],
            },
        ),
        encoding="utf-8",
    )

    benchmark = load_benchmark(path)

    assert benchmark.panels[0].substrates == (
        SubstrateReference(
            owner="wesearch",
            name="retrieval",
            revision="source-v1",
            kind="research_substrate",
        ),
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


def test_benchmark_loader_supports_categories_and_provenance(tmp_path: Path) -> None:

    path = tmp_path / "benchmark.json"
    path.write_text(
        json.dumps(
            {
                "name": "categorized",
                "objective": "measure categorized research",
                "provenance": [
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
                    provenance_refs=("generated-a",),
                    category="research",
                    manifest_path=path,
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
    definition = ResolvedBenchmark(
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
    definition = ResolvedBenchmark(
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
    definition = ResolvedBenchmark(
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
    definition = ResolvedBenchmark(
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
    definition = ResolvedBenchmark(
        name="trackinizer-memory",
        objective="test identity",
        repo="trackinizer",
        topic="long_horizon_memory",
        panels=(PanelDefinition(name="memory", objective="test identity"),),
    )
    assert definition.repo == "trackinizer"
    assert definition.topic == "long_horizon_memory"

    with pytest.raises(ValueError, match="repo and topic"):
        ResolvedBenchmark(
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


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
