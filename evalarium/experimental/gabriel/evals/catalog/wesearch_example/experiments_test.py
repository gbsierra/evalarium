"""Sidecar tests for the WeSearch example factories."""

from pathlib import Path

from evalarium.experimental.gabriel.campaigns.core.execution.executor import (
    KnowOpExecutor,
)
from evalarium.experimental.gabriel.evals.catalog.wesearch_example.experiments import (
    oscillator,
    protocol,
    wcxb,
    webmainbench,
)
from evalarium.experimental.gabriel.evals.catalog.wesearch_example.session import (
    PROOF_CASE_IDS,
)
from evalarium.experimental.gabriel.evals.core import Evaluation
from evalarium.experimental.gabriel.evals.core.execution.benchmark import (
    BenchmarkRunExecutor,
)
from evalarium.experimental.gabriel.evals.core.execution.evaluation import (
    render_prompt,
)
from evalarium.experimental.gabriel.evals.core.execution.launch import (
    stamp_run_identity,
)
from evalarium.experimental.gabriel.shared.prompts import Prompt
from evalarium.experimental.gabriel.shared.runtime import (
    EvaluationRuntime,
    KnowOpSession,
    TrackinizerGraph,
)


_FACTORY = "evalarium.experimental.gabriel.evals.catalog.wesearch_example.experiments"


def _stamped(factory_name: str) -> Evaluation.Config:
    factory = {
        "webmainbench": webmainbench,
        "wcxb": wcxb,
        "oscillator": oscillator,
    }[factory_name]
    config = factory()
    stamp_run_identity(config, f"{_FACTORY}.{factory_name}")
    return config


def test_webmainbench_factory_measures_extraction_without_sagent() -> None:
    evaluation = _stamped("webmainbench")
    built = evaluation.make()
    assert evaluation.name == "wesearch_example.webmainbench"
    assert evaluation.doc == webmainbench.__doc__
    assert not evaluation.campaigns
    assert "web_knowledge_access" in evaluation.benchmarks
    assert isinstance(built.executor, BenchmarkRunExecutor)
    assert not built.launches_sagent


def test_wcxb_factory_starts_sagent_and_scores_both_benchmarks() -> None:
    evaluation = _stamped("wcxb")
    built = evaluation.make()
    assert evaluation.name == "wesearch_example.wcxb"
    assert not evaluation.campaigns
    assert set(evaluation.benchmarks) == {
        "web_knowledge_access",
        "agentic_research",
    }
    assert isinstance(built.executor, KnowOpExecutor)
    assert built.executor.session_name == ""
    assert built.launches_sagent
    assert built.runtime.knowop.profile == ""
    assert PROOF_CASE_IDS == "2869,0361,0537"
    assert evaluation.session_paths["WESEARCH_RESULT_DIR"] == "wcxb-pages"
    assert built.runtime.knowop.session_environment["WESEARCH_CASE_IDS"] == (
        PROOF_CASE_IDS
    )
    assert set(evaluation.prompt.blocks) == {"wcxb"}
    assert evaluation.skills == ("knowop-run",)


def test_oscillator_factory_reuses_the_campaign_and_adds_wesearch() -> None:
    evaluation = _stamped("oscillator")
    built = evaluation.make()
    assert evaluation.name == "wesearch_example.oscillator"
    assert set(evaluation.campaigns) == {"oscillator"}
    assert not evaluation.benchmarks
    assert isinstance(built.executor, KnowOpExecutor)
    assert built.launches_sagent
    assert built.runtime.knowop.profile == ""
    prompt = evaluation.prompt
    assert isinstance(prompt, Prompt.Config)
    assert tuple(prompt.blocks) == (
        "topology",
        "policy",
        "deadline",
        "campaign",
        "evaluation",
    )
    assert evaluation.skills == (
        "trax",
        "trax-experiment",
        "trax-belief",
        "trax-codechange",
        "priml",
        "configgle",
        "knowop-run",
    )
    campaign_block = prompt.blocks["campaign"]
    evaluation_block = prompt.blocks["evaluation"]
    assert isinstance(campaign_block, Path)
    assert isinstance(evaluation_block, Path)
    assert campaign_block.name == "campaign.md"
    assert evaluation_block.name == "oscillator.md"
    rendered, sources, _ = render_prompt(built)
    assert any(source.endswith("campaign.md") for source in sources)
    assert sources[-1].endswith("oscillator.md")
    assert "WeSearch" in rendered
    runtime = evaluation.runtime
    assert isinstance(runtime, EvaluationRuntime.Config)
    knowop = runtime.knowop
    assert isinstance(knowop, KnowOpSession.Config)
    graph = runtime.trackinizer.graph
    assert isinstance(graph, TrackinizerGraph.Config)
    assert graph.name == "oscillator"
    assert runtime.budget.max_duration_seconds == 360


def test_protocol_declares_benchmark_and_campaign_arms() -> None:
    evaluations = protocol()
    stamped = []
    for factory_name, config in zip(
        ("webmainbench", "wcxb", "oscillator"),
        evaluations,
        strict=True,
    ):
        stamp_run_identity(config, f"{_FACTORY}.{factory_name}")
        stamped.append(config.name)
    assert tuple(stamped) == (
        "wesearch_example.webmainbench",
        "wesearch_example.wcxb",
        "wesearch_example.oscillator",
    )


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
