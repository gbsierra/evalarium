from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import json
import os
import sys

from configgle import Fig

import pytest

from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
    Benchmark,
)
from evalarium.experimental.gabriel.campaigns.core.definition.campaign import Campaign
from evalarium.experimental.gabriel.campaigns.core.execution.adapters.knowop.session import (
    KnowOpRunResult,
    KnowOpRunSpec,
)
from evalarium.experimental.gabriel.campaigns.core.execution.adapters.trackinizer.lifecycle import (
    TrackinizerLifecycleAdapter,
)
from evalarium.experimental.gabriel.campaigns.core.execution.runtime import executors
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.executors import (
    KnowOpNativeExecutor,
)
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.preflight import (
    DeploymentPreflightError,
)
from evalarium.experimental.gabriel.evals.core.execution.evaluation import Evaluation
from evalarium.experimental.gabriel.shared.prompts import (
    Prompt,
    PromptBlock,
)
from evalarium.experimental.gabriel.shared.runtime import (
    EvaluationRuntime,
    ExecutionBudget,
    KnowOpSession,
    NativeCheckout,
    TrackinizerGraph,
    TrackinizerLifecycle,
)


def _evaluation(
    tmp_path: Path,
    *,
    campaign: Campaign.Config | None = None,
    runtime: EvaluationRuntime.Config | None = None,
    target: TrackinizerGraph.Config | None = None,
    budget: ExecutionBudget.Config | None = None,
) -> Evaluation:
    config = Evaluation.Config()
    config.name = "eval"
    config.objective = "Measure."
    config.benchmarks["c"] = Benchmark.Config()
    if campaign is not None:
        config.campaigns["campaign"] = campaign
    if runtime is not None:
        config.runtime = runtime
    runtime_config = config.runtime
    assert isinstance(runtime_config, EvaluationRuntime.Config)
    if target is not None:
        runtime_config.target = target
    if budget is not None:
        runtime_config.budget = budget
    evaluation = Evaluation(config, output_dir=tmp_path / "out")
    if evaluation.target is not None and evaluation.target.service_key_name == "key":
        evaluation.target.service_key_dir = tmp_path
        evaluation.target.url = "https://trackinizer.example"
        lifecycle = evaluation.lifecycle
        deployment = getattr(lifecycle, "deployment", None)
        if deployment is not None:
            deployment.url = evaluation.target.url
    for native in evaluation.runtime.native_runtimes.values():
        if native.repository is None:
            native.repository = tmp_path
            native.python = Path(sys.executable)
    for name, value in _KNOWOP_MACHINE_BY_RUNTIME.get(id(runtime_config), {}).items():
        setattr(evaluation.runtime.knowop, name, value)
    return evaluation


def _campaign() -> Campaign.Config:
    config = Campaign.Config()
    config.name = "camp"
    return config


@dataclass(kw_only=True, slots=True)
class _Connection:
    """A started KnowOp host connection that records being stopped."""

    stopped: list[bool] = field(default_factory=list[bool])

    def stop(self) -> None:
        self.stopped.append(True)


@dataclass(kw_only=True, slots=True)
class _KnowOp:
    """Fake KnowOp: records the run spec and host starts."""

    session_id: str | None = "s-1"
    specs: list[KnowOpRunSpec] = field(default_factory=list["KnowOpRunSpec"])
    hosts: list[dict[str, object]] = field(default_factory=list[dict[str, object]])
    connection: _Connection = field(default_factory=_Connection)

    def run(self, spec: KnowOpRunSpec) -> KnowOpRunResult:
        self.specs.append(spec)
        return KnowOpRunResult(
            session_id=self.session_id,
            command=("knowop",),
            returncode=0,
            log_path=spec.log_path or Path("log"),
            waited=spec.wait,
        )

    def start(self, **fields: object) -> _Connection:
        self.hosts.append(fields)
        return self.connection


@dataclass(kw_only=True, slots=True)
class _HostConnection:
    """Stands in for ``KnowOpHostConnection``; ``start`` goes to the fake."""

    fake: _KnowOp

    def start(self, **fields: object) -> _Connection:
        return self.fake.start(**fields)


def _install_knowop(monkeypatch: pytest.MonkeyPatch) -> _KnowOp:
    fake = _KnowOp()
    monkeypatch.setattr(executors, "run_knowop", fake.run)
    monkeypatch.setattr(executors, "KnowOpHostConnection", _HostConnection(fake=fake))
    return fake


def _executor(**fields: object) -> KnowOpNativeExecutor:
    config = KnowOpNativeExecutor.Config()
    for name, value in fields.items():
        setattr(config, name, value)
    return config.make()


class _InjectedLifecycle:
    """Lifecycle stand-in returned by an injected factory."""

    class Config(Fig["_InjectedLifecycle"]):
        pass

    def __init__(self, config: Config) -> None:
        self.config = config


def test_lifecycle_for_builds_the_selected_target_adapter(tmp_path: Path) -> None:
    executor = _executor()
    assert executor.lifecycle_for(_evaluation(tmp_path)) is None
    adapter = executor.lifecycle_for(
        _evaluation(tmp_path, target=_target(tmp_path)),
    )
    assert adapter is not None
    injected = _executor(lifecycle_factory=_InjectedLifecycle.Config())
    assert isinstance(
        injected.lifecycle_for(_evaluation(tmp_path)),
        _InjectedLifecycle,
    )


def test_the_default_initial_prompt_starts_the_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _install_knowop(monkeypatch)

    _executor().execute(_evaluation(tmp_path), run_id="r")

    assert fake.specs[0].initial_prompt == (
        "Follow the evaluation instructions in the system prompt."
    )


def _target(tmp_path: Path) -> TrackinizerGraph.Config:
    target = TrackinizerGraph.Config()
    target.name = "t"
    target.graph = "g"
    target.service_key_name = "key"
    (tmp_path / "key").write_text("secret\n", encoding="utf-8")
    return target


def _native_knowop(
    *,
    capabilities: tuple[str, ...],
) -> NativeCheckout.Config:
    native = NativeCheckout.Config()
    native.owner = "knowop"
    native.revision = "r"
    native.capabilities = capabilities
    return native


def test_a_managed_remote_session_runs_against_its_target(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _install_knowop(monkeypatch)
    runtime = EvaluationRuntime.Config()
    knowop = KnowOpSession.Config()
    knowop.profile = "p"
    knowop.network_scope = "routable"
    knowop.filesystem_scope = "shared"
    knowop.session_environment["S"] = "1"
    runtime.knowop = knowop
    runtime.native_runtimes["knowop"] = _native_knowop(
        capabilities=("knowop.process_environment.v1",),
    )
    budget = ExecutionBudget.Config()
    budget.time_limit = "60"
    budget.max_cost_usd = 2.5
    campaign = _campaign()
    prompt_path = tmp_path / "p.md"
    prompt_path.write_text("P", encoding="utf-8")
    campaign.prompt = Prompt.Config(
        blocks={"prompt": PromptBlock.Config(path=prompt_path)},
    )
    campaign.skills = (tmp_path / "s.md",)
    target = _target(tmp_path)
    evaluation = _evaluation(
        tmp_path,
        runtime=runtime,
        campaign=campaign,
        target=target,
        budget=budget,
    )
    evaluation.runtime.knowop.host = "h"
    evaluation.runtime.knowop.remote_cwd = "/srv/run"
    evaluation.runtime.knowop.manage_host = True
    evaluation.runtime.knowop.session_environment_mode = "native"
    evaluation.runtime.knowop.shutdown_grace_seconds = 5.0
    evaluation.runtime.launcher_environment["L"] = "1"
    assert evaluation.target is not None
    evaluation.target.trax_command = ("trax",)
    executor = _executor(
        initial_prompt="go",
        sagent_args=("--x",),
        result_path=Path("/srv/run/result.json"),
    )
    run_id = "run-12345678"
    plan = evaluation.prepare_plan(run_id=run_id, native_revisions={"knowop": "r"})

    result = executor.execute(evaluation, run_id=run_id, plan=plan)

    run_dir = tmp_path / "out/eval/eval" / run_id
    assert (result.status, result.run_id) == ("complete", run_id)
    assert result.native_revisions == {"knowop": "r"}
    assert result.native_ids == {"knowop_session": "s-1"}
    assert result.artifacts["log"] == str(run_dir / "knowop.log")
    assert result.artifacts["campaign_result"] == "/srv/run/result.json"
    assert result.artifacts["prompt_sources"] == [str(tmp_path / "p.md")]
    assert result.artifacts["skill_sources"] == [str(tmp_path / "s.md")]
    assert isinstance(result.artifacts["prompt_sha256"], str)
    assert fake.connection.stopped == [True]
    host = fake.hosts[0]
    assert set(host) == {
        "knowop",
        "profile",
        "host",
        "environment",
        "log_path",
        "timeout_seconds",
    }
    assert (host["knowop"], host["profile"], host["host"]) == (Path("knowop"), "p", "h")
    assert (host["log_path"], host["timeout_seconds"]) == (
        run_dir / "knowop-host.log",
        300.0,
    )
    assert isinstance(host["environment"], dict)
    token = (tmp_path / "key").read_text(encoding="utf-8").strip()
    assert host["environment"]["TRACKINIZER_TOKEN"] == token
    spec = fake.specs[0]
    assert (spec.host, spec.remote_cwd, spec.cwd) == ("h", "/srv/run", None)
    assert (spec.profile, spec.session_environment_mode) == ("p", "native")
    assert spec.environment is not None
    assert spec.environment["L"] == "1"
    assert spec.session_environment == {
        "S": "1",
        "TRACKINIZER_URL": "https://trackinizer.example",
        "TRACKINIZER_TOKEN_FILE": str(tmp_path / "key"),
        "TRACKINIZER_GRAPH": "g",
    }
    assert (spec.time_limit, spec.timeout_seconds) == ("60", 65.0)
    assert spec.sagent_args == ("--max-budget-usd", "2.5", "--x")
    assert spec.trax == Path("trax")
    assert spec.session_name == "camp-eval-run-1234"
    assert spec.initial_prompt == "go"
    assert "- KnowOp host: h" in spec.system_prompt
    assert "Authoritative session environment" not in spec.system_prompt


@pytest.mark.parametrize(
    ("cwd", "expected"),
    [
        (Path("/l"), Path("/l")),
        (Path("/c"), Path("/c")),
        (None, None),
    ],
)
def test_a_local_session_runs_in_the_declared_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cwd: Path | None,
    expected: Path | None,
) -> None:
    fake = _install_knowop(monkeypatch)
    evaluation = _evaluation(tmp_path)
    executor = _executor() if cwd is None else _executor(cwd=cwd)

    executor.execute(evaluation, run_id="r")

    spec = fake.specs[0]
    assert spec.cwd == expected
    assert spec.remote_cwd == ""
    assert spec.host == ""
    assert spec.wait


def test_an_executor_directory_overrides_the_runtime_ones(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _install_knowop(monkeypatch)
    evaluation = _evaluation(tmp_path)
    executor = _executor(cwd=tmp_path, knowop=Path("ko"))

    executor.execute(evaluation, run_id="r")

    assert (fake.specs[0].cwd, fake.specs[0].knowop) == (tmp_path, Path("ko"))


def test_a_submitted_session_is_not_awaited(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_knowop(monkeypatch)
    evaluation = _evaluation(tmp_path)
    executor = _executor(submit_only=True)

    result = executor.execute(evaluation, run_id="r")

    assert result.status == "submitted"
    assert result.diagnostics == {"returncode": 0, "waited": False}


def test_a_session_without_an_id_failed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _install_knowop(monkeypatch)
    fake.session_id = None
    evaluation = _evaluation(tmp_path)
    executor = _executor()

    result = executor.execute(evaluation, run_id="r")

    assert (result.status, result.run_id) == ("failed", "r")
    assert result.failure_reason == "KnowOp completed without returning a session id"
    assert result.artifacts == {"log": str(tmp_path / "out/eval/eval/r/knowop.log")}


_KNOWOP_MACHINE = {
    "host",
    "placement",
    "remote_cwd",
    "session_environment_mode",
    "shutdown_grace_seconds",
    "manage_host",
}
_KNOWOP_MACHINE_BY_RUNTIME: dict[int, dict[str, object]] = {}
_KNOWOP_RUNTIMES: list[EvaluationRuntime.Config] = []


def _knowop_runtime(**fields: object) -> EvaluationRuntime.Config:
    runtime = EvaluationRuntime.Config()
    knowop = KnowOpSession.Config()
    machine: dict[str, object] = {}
    for name, value in fields.items():
        if name in _KNOWOP_MACHINE:
            machine[name] = value
        else:
            setattr(knowop, name, value)
    runtime.knowop = knowop
    # Keep the config alive. Machine fields are stored by id, and a collected
    # config can hand that id to a later runtime.
    _KNOWOP_RUNTIMES.append(runtime)
    _KNOWOP_MACHINE_BY_RUNTIME[id(runtime)] = machine
    return runtime


@pytest.mark.parametrize(
    ("runtime", "message"),
    [
        (
            _knowop_runtime(manage_host=True, profile="p"),
            "ValueError: managed KnowOp host requires knowop_host and knowop_profile",
        ),
        (
            _knowop_runtime(session_environment_mode="native"),
            "RuntimeError: native session environment requires a pinned KnowOp runtime",
        ),
    ],
)
def test_an_unusable_session_setup_is_a_failed_result(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    runtime: EvaluationRuntime.Config,
    message: str,
) -> None:
    fake = _install_knowop(monkeypatch)
    evaluation = _evaluation(tmp_path, runtime=runtime)
    executor = _executor()

    result = executor.execute(evaluation, run_id="r")

    assert (result.status, result.failure_reason) == ("failed", message)
    assert result.run_id == "r"
    assert fake.specs == []


def test_a_native_session_environment_needs_the_runtime_capability(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _install_knowop(monkeypatch)
    runtime = _knowop_runtime(session_environment_mode="native")
    runtime.native_runtimes["knowop"] = _native_knowop(capabilities=())
    evaluation = _evaluation(tmp_path, runtime=runtime)

    result = _executor().execute(evaluation, run_id="r")

    assert result.failure_reason == (
        "RuntimeError: KnowOp runtime is missing required capabilities: "
        "knowop.process_environment.v1"
    )
    assert fake.specs == []


def test_typed_knowop_runtime_places_the_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _install_knowop(monkeypatch)
    runtime = _knowop_runtime(connection_check=True)
    assert isinstance(runtime.knowop, KnowOpSession.Config)
    runtime.knowop.profile = "vp"
    evaluation = _evaluation(tmp_path, runtime=runtime)
    evaluation.runtime.knowop.host = "vh"
    evaluation.runtime.knowop.remote_cwd = "/srv/v"
    evaluation.runtime.knowop.placement = "host"

    _executor(cwd=Path("/c")).execute(evaluation, run_id="r")

    spec = fake.specs[0]
    assert (spec.profile, spec.host, spec.remote_cwd) == ("vp", "vh", "/srv/v")
    assert spec.cwd == Path("/c")
    assert spec.check_connection


def _loopback_runtime(network_scope: str) -> EvaluationRuntime.Config:
    return _knowop_runtime(host="h", remote_cwd="/srv", network_scope=network_scope)


def _loopback_target() -> TrackinizerGraph.Config:
    target = TrackinizerGraph.Config()
    target.name = "t"
    return target


def test_a_remote_session_cannot_reach_an_undeclared_loopback_target(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _install_knowop(monkeypatch)
    evaluation = _evaluation(
        tmp_path,
        runtime=_loopback_runtime(""),
        target=_loopback_target(),
    )
    assert evaluation.target is not None
    evaluation.target.url = "http://127.0.0.1:1"

    with pytest.raises(DeploymentPreflightError):
        _executor().execute(evaluation, run_id="r")

    assert fake.specs == []


def test_a_declared_loopback_scope_lets_a_remote_session_reach_its_target(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _install_knowop(monkeypatch)
    evaluation = _evaluation(
        tmp_path,
        runtime=_loopback_runtime("loopback"),
        target=_loopback_target(),
    )
    assert evaluation.target is not None
    evaluation.target.url = "http://127.0.0.1:1"

    _executor().execute(evaluation, run_id="r")

    assert fake.specs[0].host == "h"


def test_a_fractional_time_limit_is_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_knowop(monkeypatch)
    budget = ExecutionBudget.Config()
    budget.time_limit = "1.5"
    evaluation = _evaluation(tmp_path, budget=budget)
    executor = _executor()

    result = executor.execute(evaluation, run_id="r")

    assert result.failure_reason == (
        "ValueError: KnowOp time limits must be whole seconds"
    )


def test_a_budgeted_wait_bounds_the_session(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _install_knowop(monkeypatch)
    budget = ExecutionBudget.Config()
    budget.timeout_seconds = "30"
    evaluation = _evaluation(tmp_path, budget=budget)
    executor = _executor(connection_check=True)

    executor.execute(evaluation, run_id="r")

    assert fake.specs[0].timeout_seconds == 30.0
    assert fake.specs[0].check_connection


def _prompt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    runtime: EvaluationRuntime.Config | None = None,
    campaign: Campaign.Config | None = None,
    target: TrackinizerGraph.Config | None = None,
    budget: ExecutionBudget.Config | None = None,
) -> str:
    fake = _install_knowop(monkeypatch)
    evaluation = _evaluation(
        tmp_path,
        runtime=runtime,
        campaign=campaign,
        target=target,
        budget=budget,
    )
    executor = _executor()
    executor.execute(evaluation, run_id="r")
    return fake.specs[0].system_prompt


@pytest.mark.parametrize(
    ("limit", "lines"),
    [
        (
            "100",
            (
                "- Parent session limit: 100 seconds\n"
                "- Reserve at least 20 seconds for result drain\n"
                "- Child-work deadline: stop submitting work by 80 seconds\n"
            ),
        ),
        (
            "1000",
            (
                "- Parent session limit: 1000 seconds\n"
                "- Reserve at least 200 seconds for result drain\n"
            ),
        ),
        ("3000", "- Reserve at least 300 seconds for result drain\n"),
        ("200", "- Reserve at least 120 seconds for result drain\n"),
        (
            None,
            "- Parent session limit: provider-defined; reserve drain time explicitly\n",
        ),
    ],
)
def test_the_system_prompt_reserves_drain_time(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    limit: str | None,
    lines: str,
) -> None:
    budget = ExecutionBudget.Config()
    if limit is not None:
        budget.time_limit = limit

    prompt = _prompt(tmp_path, monkeypatch, budget=budget)

    assert lines in prompt
    assert "- KnowOp profile: <unspecified>" in prompt
    assert "- Campaign result JSON: " in prompt
    assert prompt.split("- Campaign result JSON: ", 1)[1].startswith("/")
    assert "Resolved native target context" not in prompt
    assert "use the exact command" not in prompt


def test_a_bare_system_prompt_states_the_defaults(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _install_knowop(monkeypatch)

    _executor().execute(_evaluation(tmp_path), run_id="r")

    spec = fake.specs[0]
    assert (spec.knowop, spec.trax, spec.time_limit) == (Path("knowop"), None, "")
    assert spec.system_prompt == (
        "\n\nResolved native execution target for this run (authoritative):\n"
        "- KnowOp executable: knowop\n"
        "- KnowOp profile: <unspecified>\n"
        "- KnowOp host: <unspecified>\n"
        f"- Campaign result JSON: {(tmp_path / 'out/eval/eval/r/campaign-result.json').resolve()}\n"
        "- Parent session limit: provider-defined; reserve drain time explicitly\n"
        "Resolved evaluation objective (authoritative):\n"
        "Measure.\n"
        "When invoking native tools, use the authoritative values above; do "
        "not use saved defaults or another campaign.\n"
    )


def test_the_system_prompt_states_every_authoritative_value(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _install_knowop(monkeypatch)
    runtime = _knowop_runtime(profile="p", host="h")
    assert isinstance(runtime.knowop, KnowOpSession.Config)
    runtime.knowop.session_environment["RUN"] = "x"
    url = "https://trackinizer.example"
    target = TrackinizerGraph.Config()
    target.name = "t"
    target.graph = "g"
    budget = ExecutionBudget.Config()
    budget.time_limit = "120"
    evaluation_placement = "current"
    campaign = _manifest(tmp_path, {"a": {"acquisition": "fetch.md"}})
    prompt_path = tmp_path / "p.md"
    prompt_path.write_text("P {{RUN}} {{OTHER}}", encoding="utf-8")
    campaign.prompt = Prompt.Config(
        blocks={"prompt": PromptBlock.Config(path=prompt_path)},
    )
    manifest = tmp_path / "inputs.json"
    evaluation = _evaluation(
        tmp_path,
        runtime=runtime,
        campaign=campaign,
        target=target,
        budget=budget,
    )
    evaluation.runtime.knowop.placement = evaluation_placement
    assert evaluation.target is not None
    evaluation.target.url = url

    _executor(knowop=Path("/opt/ko"), result_path=Path("/r.json")).execute(
        evaluation,
        run_id="r",
    )

    spec = fake.specs[0]
    assert (spec.knowop, spec.profile, spec.host) == (Path("/opt/ko"), "p", "")
    trax = f"env TRACKINIZER_URL={url} trackinizer"
    assert spec.system_prompt == (
        "P x {{OTHER}}"
        "\n\nResolved native execution target for this run (authoritative):\n"
        "- KnowOp executable: /opt/ko\n"
        "- KnowOp profile: p\n"
        "- KnowOp host: <unspecified>\n"
        "- Campaign result JSON: /r.json\n"
        "- Parent session limit: 120 seconds\n"
        "- Reserve at least 120 seconds for result drain\n"
        "- Child-work deadline: stop submitting work by 0 seconds\n"
        "Resolved native target context (authoritative):\n"
        f"- Trackinizer URL: {url}\n"
        f"- Trax executable: {trax}\n"
        "- graph target: g\n"
        "Resolved evaluation objective (authoritative):\n"
        "Measure.\n"
        "Authoritative session environment (use these exact values):\n"
        "- RUN=x\n"
        "- TRACKINIZER_GRAPH=g\n"
        f"- TRACKINIZER_URL={url}\n"
        "When invoking native tools, use the authoritative values above; do "
        "not use saved defaults or another campaign.\n"
        "When invoking the target's native tools, use the exact command "
        f"provided above: {trax}. Do not use a saved default "
        "or an unqualified executable.\n"
        "For native inputs, follow the input contract below exactly. Do not "
        "retype revisions from memory or invent a second acquisition recipe; "
        "record any acquisition failure before retrying.\n\n"
        "Authoritative campaign input contract:\n"
        f"# {manifest}\n{manifest.read_text(encoding='utf-8')}\n\n"
        f"# {tmp_path / 'fetch.md'}\nfetch it\n"
    )


def _manifest(tmp_path: Path, inputs: object) -> Campaign.Config:
    manifest = tmp_path / "inputs.json"
    manifest.write_text(json.dumps({"inputs": inputs}), encoding="utf-8")
    (tmp_path / "fetch.md").write_text("fetch it\n", encoding="utf-8")
    campaign = _campaign()
    campaign.input_manifest = manifest
    return campaign


@pytest.mark.parametrize(
    "inputs",
    [
        [{"acquisition": "fetch.md"}, {"acquisition": "absent.md"}, {}],
        {"a": {"acquisition": "fetch.md"}},
    ],
)
def test_the_system_prompt_carries_the_input_contract(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    inputs: object,
) -> None:
    prompt = _prompt(tmp_path, monkeypatch, campaign=_manifest(tmp_path, inputs))

    assert "Authoritative campaign input contract:\n" in prompt
    assert f"# {tmp_path / 'inputs.json'}\n" in prompt
    assert f"# {tmp_path / 'fetch.md'}\nfetch it" in prompt
    assert f"# {tmp_path / 'absent.md'}" not in prompt


@pytest.mark.parametrize("document", ["{}", '{"inputs": 5}'])
def test_a_manifest_without_usable_inputs_is_the_whole_contract(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    document: str,
) -> None:
    manifest = tmp_path / "inputs.json"
    manifest.write_text(document, encoding="utf-8")
    campaign = _campaign()
    campaign.input_manifest = manifest

    prompt = _prompt(tmp_path, monkeypatch, campaign=campaign)

    assert prompt.endswith(
        f"Authoritative campaign input contract:\n# {manifest}\n{document}\n",
    )


def test_an_unreadable_input_file_is_skipped(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    campaign = _manifest(
        tmp_path,
        [{"acquisition": "locked.md"}, {"acquisition": "fetch.md"}],
    )
    locked = tmp_path / "locked.md"
    locked.write_text("locked\n", encoding="utf-8")
    locked.chmod(0)
    if os.access(locked, os.R_OK):
        pytest.skip("running as a user who can read any file")

    prompt = _prompt(tmp_path, monkeypatch, campaign=campaign)

    assert f"# {locked}" not in prompt
    assert prompt.endswith(f"\n\n# {tmp_path / 'fetch.md'}\nfetch it\n")


def test_an_unreadable_input_contract_is_left_out(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    campaign = _manifest(tmp_path, [])
    assert campaign.input_manifest is not None
    campaign.input_manifest.chmod(0)
    if os.access(campaign.input_manifest, os.R_OK):
        pytest.skip("running as a user who can read any file")

    prompt = _prompt(tmp_path, monkeypatch, campaign=campaign)

    assert "input contract" not in prompt


@pytest.mark.parametrize("manifest", [None, Path("absent.json")])
def test_a_campaign_without_an_input_manifest_has_no_contract(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    manifest: Path | None,
) -> None:
    campaign = _campaign()
    campaign.input_manifest = None if manifest is None else tmp_path / manifest

    prompt = _prompt(tmp_path, monkeypatch, campaign=campaign)

    assert "input contract" not in prompt


def test_a_trackinizer_lifecycle_takes_the_declared_exports(tmp_path: Path) -> None:
    target = TrackinizerGraph.Config()
    target.name = "t"
    config = TrackinizerLifecycle.Config()
    config.initial_export = tmp_path / "seed.jsonl"
    config.final_export = True
    adapter = TrackinizerLifecycleAdapter(config.make())
    adapter.bind(target.make())

    assert adapter.target is not None
    assert (adapter.initial_export, adapter.final_export) == (
        tmp_path / "seed.jsonl",
        True,
    )


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
