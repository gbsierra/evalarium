"""Sidecar tests for local Trackinizer deployment mechanics."""

from pathlib import Path

import pytest

from evalarium.experimental.gabriel.campaigns.core.definition.runtime_config import (
    TrackinizerTarget,
)
from evalarium.experimental.gabriel.evals.core.adapters.trackinizer_deployment import (
    LocalTrackinizerDeployment,
)


def _deployment(tmp_path: Path, *, isolated: bool = True) -> LocalTrackinizerDeployment:
    target = TrackinizerTarget.Config()
    target.name = "test-trackinizer"
    target.database_args = ("--engine", "pglite", "--datadir", str(tmp_path / "db"))
    target.isolate_datadir_per_run = isolated
    target.url = "http://127.0.0.1:8892"
    target.command = ("trackinizer",)
    target.auth_mode = "no-auth"
    return LocalTrackinizerDeployment(
        target.make(),
        environment={"KEEP": "yes"},
        probe=lambda _url, _timeout: {},
        probe_timeout=1.0,
    )


def test_database_args_flags_and_environment(tmp_path: Path) -> None:
    deployment = _deployment(tmp_path)
    assert deployment.database_args_for_run(tmp_path / "evidence")[-1].endswith(
        "evidence/trackinizer-data",
    )
    assert deployment._server_flags("http://127.0.0.1:8892")[-2:] == [
        "--log-level",
        "INFO",
    ]
    assert deployment._command_environment() == {"KEEP": "yes"}
    assert deployment.stop() is False


def test_invalid_isolation_and_url_are_rejected(tmp_path: Path) -> None:
    deployment = _deployment(tmp_path)
    deployment.target.database_args = ("--engine", "pglite")
    with pytest.raises(RuntimeError, match="requires --datadir"):
        deployment.database_args_for_run(tmp_path)
    with pytest.raises(RuntimeError, match="host and port"):
        deployment._server_flags("http://localhost")


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
