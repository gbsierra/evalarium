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
    QUESTIONS_PATH,
    wcxb_session_env,
)
from evalarium.experimental.gabriel.evals.core import (
    BenchmarkRunExecutor,
    Evaluation,
    IntegrationBinding,
)
from evalarium.experimental.gabriel.shared.prompts import Prompt
from evalarium.experimental.gabriel.shared.runtime import (
    EvaluationRuntime,
    ExecutionBudget,
    KnowOpSession,
    NativeCheckout,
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

    runtime = evaluation.runtime = EvaluationRuntime.Config()
    budget = runtime.budget = ExecutionBudget.Config()
    budget.max_duration_seconds = 1800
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
    knowop.filesystem_scope = "shared"
    sagent = runtime.sagent = SagentModel.Config()
    sagent.model_provider = "openai-sub"
    sagent.model = "luna-6.0"
    sagent.effort = "low"

    prompt = evaluation.prompt = Prompt.Config()
    prompt.blocks["wcxb"] = _CWD / "prompts" / "wcxb.md"
    evaluation.inputs = (QUESTIONS_PATH,)
    evaluation.skills = ("trax", "trax-experiment", "knowop-run")

    integration = IntegrationBinding.Config()
    integration.name = "wesearch.wcxb"
    integration.session_env_builder = wcxb_session_env
    evaluation.integrations = [integration]
    return evaluation


def oscillator() -> Evaluation.Config:
    """Campaign layer: Oscillator hillclimb with WeSearch available."""
    evaluation = Evaluation.Config()

    campaign = oscillator_campaign()
    evaluation.campaigns["oscillator"] = campaign
    evaluation.executor = KnowOpExecutor.Config()
    evaluation.trackinizer_phases = (
        "preflight",
        "prepare",
        "inspect",
        "collect_artifacts",
    )

    runtime = evaluation.runtime = EvaluationRuntime.Config()
    budget = runtime.budget = ExecutionBudget.Config()
    budget.max_duration_seconds = 360
    knowop = runtime.knowop = KnowOpSession.Config()
    knowop.filesystem_scope = "shared"
    sagent = runtime.sagent = SagentModel.Config()
    sagent.model_provider = "openai-sub"
    sagent.model = "luna-6.0"
    sagent.effort = "low"

    priml = NativeCheckout.Config()
    priml.owner = "priml"
    priml.revision = "local"
    runtime.native_runtimes["priml"] = priml

    trackinizer = runtime.trackinizer = Trackinizer.Config()
    graph = trackinizer.graph = TrackinizerGraph.Config()
    graph.name = "oscillator"
    graph.capabilities = ("trackinizer.environment_lifecycle.v1",)
    graph.profile = "wesearch-oscillator"
    graph.graph = "wesearch-oscillator"
    graph.auth_mode = "no-auth"
    trackinizer.final_export = True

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
