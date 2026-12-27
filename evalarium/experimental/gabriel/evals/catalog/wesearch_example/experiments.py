"""Configgle experiment factories for the WeSearch example."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from evalarium.experimental.gabriel.benchmarks.catalog.wesearch.configs import (
    agentic_research,
    web_knowledge_access,
)
from evalarium.experimental.gabriel.campaigns.catalog.oscillator.campaign import (
    oscillator as oscillator_campaign,
)
from evalarium.experimental.gabriel.campaigns.core.execution.executor import (
    KnowOpExecutor,
)
from evalarium.experimental.gabriel.evals.catalog.wesearch_example.session import (
    PROOF_CASE_IDS,
    QUESTIONS_PATH,
)
from evalarium.experimental.gabriel.evals.core import (
    BenchmarkRunExecutor,
    Evaluation,
)
from evalarium.experimental.gabriel.shared.prompts import Prompt
from evalarium.experimental.gabriel.shared.runtime import (
    EvaluationRuntime,
    ExecutionBudget,
    KnowOpSession,
    SagentModel,
    Trackinizer,
    TrackinizerGraph,
)


_CWD: Final[Path] = Path(__file__).resolve().parent
_BLOCKS: Final[Path] = _CWD.parents[2] / "shared" / "prompts" / "blocks"


def webmainbench() -> Evaluation.Config:
    """Library layer: measure WeSearch HTML extraction on WebMainBench."""
    evaluation = Evaluation.Config()

    evaluation.benchmarks["web_knowledge_access"] = web_knowledge_access()
    evaluation.executor = BenchmarkRunExecutor.Config()
    return evaluation


def wcxb() -> Evaluation.Config:
    """Sagent layer: fetch WCXB pages, then score both WeSearch benchmarks."""
    evaluation = Evaluation.Config()

    evaluation.benchmarks["web_knowledge_access"] = web_knowledge_access()
    evaluation.benchmarks["agentic_research"] = agentic_research()
    evaluation.executor = KnowOpExecutor.Config()

    runtime = evaluation.runtime = EvaluationRuntime.Config()
    budget = runtime.budget = ExecutionBudget.Config()
    budget.max_duration_seconds = 3600
    knowop = runtime.knowop = KnowOpSession.Config()
    sagent = runtime.sagent = SagentModel.Config()
    sagent.model_provider = "openai-sub"
    sagent.model = "luna-6.0"
    sagent.effort = "low"

    prompt = evaluation.prompt = Prompt.Config()
    prompt.blocks["wcxb"] = _CWD / "prompts" / "wcxb.md"
    evaluation.inputs = (QUESTIONS_PATH,)
    evaluation.skills = ("knowop-run",)
    knowop.session_environment["WESEARCH_CASE_IDS"] = PROOF_CASE_IDS
    knowop.session_environment["WESEARCH_QUESTIONS_PATH"] = str(QUESTIONS_PATH)
    evaluation.session_paths["WESEARCH_RESULT_DIR"] = "wcxb-pages"
    return evaluation


def oscillator() -> Evaluation.Config:
    """Campaign layer: Oscillator hillclimb with WeSearch available."""
    evaluation = Evaluation.Config()

    campaign = oscillator_campaign()
    evaluation.campaigns["oscillator"] = campaign
    evaluation.executor = KnowOpExecutor.Config()

    runtime = evaluation.runtime = EvaluationRuntime.Config()
    budget = runtime.budget = ExecutionBudget.Config()
    budget.max_duration_seconds = 360
    sagent = runtime.sagent = SagentModel.Config()
    sagent.model_provider = "openai-sub"
    sagent.model = "luna-6.0"
    sagent.effort = "low"

    trackinizer = runtime.trackinizer = Trackinizer.Config()
    graph = trackinizer.graph = TrackinizerGraph.Config()
    graph.name = "oscillator"
    graph.capabilities = ("trackinizer.environment_lifecycle.v1",)
    graph.profile = "wesearch-oscillator"
    graph.graph = "wesearch-oscillator"
    graph.auth_mode = "no-auth"
    trackinizer.final_export = True
    trackinizer.phases = (
        "preflight",
        "prepare",
        "inspect",
        "collect_artifacts",
    )

    prompt = evaluation.prompt = Prompt.Config()
    prompt.blocks["topology"] = _BLOCKS / "topologies" / "recursive_swarm.md"
    prompt.blocks["policy"] = _BLOCKS / "policies" / "execution_coordination.md"
    prompt.blocks["deadline"] = _BLOCKS / "policies" / "deadline.md"
    campaign_prompt = campaign.prompt
    assert isinstance(campaign_prompt, Prompt.Config)
    prompt.blocks["campaign"] = campaign_prompt.blocks["campaign"]
    prompt.blocks["evaluation"] = _CWD / "prompts" / "oscillator.md"
    evaluation.skills = (
        "trax",
        "trax-experiment",
        "trax-belief",
        "trax-codechange",
        "priml",
        "configgle",
        "knowop-run",
    )
    return evaluation


def protocol() -> tuple[Evaluation.Config, Evaluation.Config, Evaluation.Config]:
    """Return the WebMainBench, WCXB, and Oscillator WeSearch evaluations."""
    return webmainbench(), wcxb(), oscillator()


__all__ = ["oscillator", "protocol", "wcxb", "webmainbench"]
