"""Thin binding to KnowOp's native Sagent launcher.

KnowOp owns session creation, host placement, time limits, identity, and
stopping. This module only constructs the documented ``knowop run`` command,
passes Sagent arguments through unchanged, and captures the native session id.

When ``session_environment_mode`` is ``native``, the caller must select a
KnowOp runtime declaring ``knowop.process_environment.v1``. That capability is
implemented by the native transport; this adapter does not reimplement it.
Prompt mode is an explicit compatibility path for older servers and does not
forward environment variables.
"""
# pyright: reportAny=false, reportExplicitAny=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO, cast

import json
import os
import re
import signal
import subprocess
import time


class KnowOpDeploymentError(RuntimeError):
    """The selected KnowOp server cannot provide the requested transport.

    A distinct error makes a failed deployment or unsupported native capability
    clear campaign evidence. KnowOp still owns the underlying server error and
    transport behavior.
    """


class KnowOpExecutionTimeout(TimeoutError):  # noqa: N818 -- Renaming would break the public API.
    """A native KnowOp launch or wait exceeded its operator timeout.

    It carries the session id and downloaded journal so a timed-out run remains
    visible in its receipt. KnowOp still owns stopping the session.
    """

    def __init__(
        self,
        message: str,
        *,
        session_id: str | None = None,
        session_log: Path | None = None,
    ) -> None:
        """Keep native session evidence attached to the timeout."""
        super().__init__(message)
        self.session_id = session_id
        self.session_log = session_log


class KnowOpHostConnection:  # pragma: no cover -- live KnowOp transport boundary.
    """Own one foreground host connection for a native campaign run.

    When a campaign requests a managed host, this starts the documented KnowOp
    connection, waits for the selected host to come online, and stops the
    connection during cleanup. KnowOp owns the host service and protocol.
    """

    def __init__(self, process: subprocess.Popen[str], log_path: Path) -> None:
        """Remember the native process and its campaign log."""
        self._process = process
        self.log_path = log_path

    @classmethod
    def start(
        cls,
        *,
        knowop: Path,
        profile: str,
        host: str,
        environment: Mapping[str, str],
        log_path: Path,
        timeout_seconds: float = 30.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> KnowOpHostConnection:
        """Start the native connection and wait for the selected host online.

        Args:
          knowop: The KnowOp CLI.
          profile: The KnowOp profile.
          host: The host to connect as.
          environment: The connection process's environment.
          log_path: Where the connection logs; its parent is created.
          timeout_seconds: How long to wait for the host to come online.
          sleep: Waits between status checks.

        Returns:
          connection: The running connection.

        Raises:
          KnowOpDeploymentError: If the connection exits, or the host does not
            come online in time.

        """
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("wb") as handle:
            process = subprocess.Popen(  # noqa: S603 -- The argv is the KnowOp CLI's own.
                [
                    str(knowop),
                    "--profile",
                    profile,
                    "connect",
                    "--foreground",
                    "--name",
                    host,
                    "--force-user-env",
                ],
                env=dict(environment),
                stdout=handle,
                stderr=subprocess.STDOUT,
                text=True,
            )
            if _await_host(
                process,
                handle,
                knowop=knowop,
                profile=profile,
                host=host,
                environment=environment,
                timeout_seconds=timeout_seconds,
                sleep=sleep,
            ):
                return cls(process, log_path)
        raise KnowOpDeploymentError(
            f"KnowOp host {host!r} did not become online; see {log_path}",
        )

    def stop(self, *, grace_seconds: float = 10.0) -> None:
        """Stop the managed native connection during campaign cleanup.

        Args:
          grace_seconds: How long to wait after an interrupt before terminating.

        """
        if self._process.poll() is not None:
            return
        self._process.send_signal(signal.SIGINT)
        try:
            self._process.wait(timeout=grace_seconds)
        except subprocess.TimeoutExpired:
            self._process.terminate()
            self._process.wait(timeout=grace_seconds)


@dataclass(frozen=True, slots=True, kw_only=True)
class KnowOpRunSpec:
    """Inputs for one native ``knowop run`` invocation.

    ``sagent_args`` are deliberately opaque. Sagent parses them; Rekursiv does
    not duplicate Sagent's provider, model, tool, or budget configuration.
    KnowOp and Sagent own the meaning of the command flags and session fields.
    """

    knowop: Path
    sagent_args: tuple[str, ...] = ()
    cwd: Path | None = None
    profile: str = ""
    host: str = ""
    check_connection: bool = False
    remote_cwd: str = ""
    environment: Mapping[str, str] | None = None
    """Environment for the local launcher; ``None`` inherits this process's."""

    session_environment: Mapping[str, str] = field(default_factory=dict[str, str])
    """Explicit non-secret environment to carry into the remote session."""

    session_environment_mode: str = "prompt"
    """Whether to use native ``--env`` or the system-prompt channel."""

    system_prompt: str = ""
    """Campaign instructions appended through KnowOp's native Sagent flag."""

    initial_prompt: str = ""
    """First user task delivered through KnowOp's native session relay."""

    session_name: str = ""
    """Optional Chat name for the native session."""

    trax: Path | None = None
    """Native ``trax`` executable used for session input delivery."""

    time_limit: str = ""
    """KnowOp's native wall-clock limit, passed before the ``--`` separator."""

    timeout_seconds: float | None = None
    launch_attempts: int = 2
    launch_retry_delay_seconds: float = 1.0
    wait: bool = False
    log_path: Path | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class KnowOpRunResult:
    """Native KnowOp identity and process facts, not a duplicate session model.

    These facts feed receipts and failure evidence; KnowOp remains the source of
    truth for the session itself.
    """

    session_id: str | None
    command: tuple[str, ...]
    returncode: int
    log_path: Path
    waited: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class KnowOpSessionState:
    """Small live-state projection returned by native ``knowop status``."""

    session_id: str
    state: str
    profile: str | None = None
    host: str | None = None
    run: str | None = None
    cwd: str | None = None
    knowop_version: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class KnowOpSessionHandle:  # pragma: no cover -- live KnowOp session boundary.
    """Ephemeral control handle reconstructed from a native session reference."""

    knowop: Path
    session_id: str
    profile: str | None = None
    cwd: Path | None = None
    environment: Mapping[str, str] | None = None

    @classmethod
    def from_native_ref(cls, reference: Mapping[str, object]) -> KnowOpSessionHandle:
        """Reconstitute a handle from a receipt's plain native reference.

        Args:
          reference: Plain native session reference from a receipt.

        Returns:
          handle: Reconstructed session control handle.

        """
        session_id = reference.get("session_id")
        executable = reference.get("executable")
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("KnowOp native reference requires session_id")
        if not isinstance(executable, str) or not executable.strip():
            raise ValueError("KnowOp native reference requires executable")
        raw_cwd = reference.get("cwd")
        raw_profile = reference.get("profile")
        return cls(
            knowop=Path(executable),
            session_id=session_id,
            profile=raw_profile if isinstance(raw_profile, str) else None,
            cwd=Path(raw_cwd) if isinstance(raw_cwd, str) else None,
        )

    def status(self, *, timeout_seconds: float = 30.0) -> KnowOpSessionState:
        """Query the native live-run index for this session.

        Args:
          timeout_seconds: Maximum time to wait for the status command.

        Returns:
          state: The current native session state.

        """
        command = self._command("status", "--json")
        completed = self._run(command, timeout_seconds=timeout_seconds)
        output = completed.stdout + completed.stderr
        if completed.returncode:
            raise KnowOpDeploymentError(f"KnowOp status failed: {output.strip()}")
        try:
            payload = cast(Mapping[str, Any], json.loads(completed.stdout))
        except ValueError as error:
            raise KnowOpDeploymentError(
                "KnowOp status --json returned invalid JSON",
            ) from error
        logins = cast(Iterable[Mapping[str, Any]], payload.get("logins", ()))
        for login in logins:
            if self.profile is not None and login.get("profile") != self.profile:
                continue
            for host in cast(Iterable[Mapping[str, Any]], login.get("hosts", ()) or ()):
                for run in cast(
                    Iterable[Mapping[str, Any]],
                    host.get("runs", ()) or (),
                ):
                    if str(run.get("session_id", "")) != self.session_id:
                        continue
                    return KnowOpSessionState(
                        session_id=self.session_id,
                        state="running",
                        profile=(
                            str(login.get("profile"))
                            if login.get("profile") is not None
                            else self.profile
                        ),
                        host=str(host.get("name")) if host.get("name") else None,
                        run=str(run.get("run")) if run.get("run") else None,
                        cwd=str(run.get("cwd")) if run.get("cwd") else None,
                        knowop_version=(
                            str(host.get("knowop_version"))
                            if host.get("knowop_version")
                            else None
                        ),
                    )
        return KnowOpSessionState(
            session_id=self.session_id,
            state="not_live",
            profile=self.profile,
        )

    def stop(
        self,
        *,
        timeout_seconds: float = 30.0,
    ) -> subprocess.CompletedProcess[str]:
        """Stop the session through KnowOp's native lifecycle command.

        Args:
          timeout_seconds: Maximum time to wait for the stop command.

        Returns:
          completed: The native command result.

        """
        command = self._command("run", "--stop", self.session_id)
        completed = self._run(command, timeout_seconds=timeout_seconds)
        if completed.returncode:
            raise subprocess.CalledProcessError(
                completed.returncode,
                command,
                output=completed.stdout + completed.stderr,
            )
        return completed

    def download(self, destination: Path, *, timeout_seconds: float = 30.0) -> Path:
        """Download native session records without interpreting their contents.

        Args:
          destination: Local destination for the downloaded session record.
          timeout_seconds: Maximum time to wait for the download command.

        Returns:
          destination: The downloaded record path.

        """
        if self.profile is None or self.profile == "":
            raise ValueError(
                "KnowOp profile is required when downloading a session",  # pragma: no mutate[diagnostic-text] -- Error wording is noncontractual.
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        command = self._command(
            "session",
            "download",
            self.session_id,
            "-o",
            str(destination),
        )
        completed = self._run(command, timeout_seconds=timeout_seconds)
        if completed.returncode or not destination.is_file():
            raise subprocess.CalledProcessError(
                completed.returncode or 1,
                command,
                output=completed.stdout + completed.stderr,
            )
        return destination

    def _command(self, *arguments: str) -> list[str]:
        command = [str(self.knowop)]
        if self.profile is not None and self.profile != "":
            command.extend(("--profile", self.profile))
        command.extend(arguments)
        return command

    def _run(
        self,
        command: list[str],
        *,
        timeout_seconds: float | None,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603 -- Validated KnowOp CLI boundary.
            command,
            cwd=str(self.cwd) if self.cwd else None,
            env=dict(os.environ if self.environment is None else self.environment),
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )


def run_knowop(
    spec: KnowOpRunSpec,
) -> KnowOpRunResult:  # pragma: no cover -- live KnowOp launch boundary.
    """Run Sagent through KnowOp's documented CLI boundary.

    KnowOp remains responsible for session lifecycle and remote execution. This
    translates the spec into ``knowop run``, keeps the launcher's output, and,
    when asked, delivers the first prompt and waits for the session, stopping it
    and keeping its journal if the wait times out.

    Args:
      spec: The launch.

    Returns:
      result: The session id, command, and log.

    Raises:
      ValueError: If the spec is inconsistent.
      KnowOpDeploymentError: If the host is offline, or the server rejects
        native environment forwarding.
      KnowOpExecutionTimeout: If the launch or wait times out.
      RuntimeError: If no session id came back for a prompt or wait.
      subprocess.CalledProcessError: If a KnowOp command fails.

    """
    if spec.session_environment_mode not in {"prompt", "native"}:
        raise ValueError(
            "session_environment_mode must be 'prompt' or 'native'",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
        )
    if spec.launch_attempts < 1:
        raise ValueError(
            "launch_attempts must be at least one",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
        )
    if spec.launch_retry_delay_seconds < 0:
        raise ValueError(
            "launch_retry_delay_seconds must be non-negative",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
        )
    if spec.check_connection:
        validate_knowop_connection(spec)
    command = [str(spec.knowop), *_profile(spec), "run", "--headless"]
    if spec.session_name:
        command.extend(("--name", spec.session_name))
    if spec.time_limit:
        command.extend(("--time", _knowop_time_limit(spec.time_limit)))
    if spec.session_environment_mode == "native":
        for name, value in sorted(spec.session_environment.items()):
            command.extend(("--env", f"{name}={value}"))
    if spec.host:
        command.extend(("--on", spec.host))
    if spec.remote_cwd:
        command.extend(("--cwd", spec.remote_cwd))
    system_prompt = ("--append-system-prompt", spec.system_prompt)
    command.extend(
        ("--", *(system_prompt if spec.system_prompt else ()), *spec.sagent_args),
    )
    log_path = (spec.log_path or Path("knowop-run.log")).expanduser().resolve()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    completed = _launch(spec, command)
    output = completed.stdout + completed.stderr
    log_path.write_bytes(output.encode())
    if completed.returncode:
        lowered = output.lower()
        if (
            spec.session_environment_mode == "native"
            and "422" in lowered
            and "environment" in lowered
        ):
            # pragma: no mutate[diagnostic-text] start -- Error wording is for people.
            raise KnowOpDeploymentError(
                "KnowOp server rejected native session environment forwarding. "
                "Upgrade the selected KnowOp server to the ProcessSpec.environment "
                "revision, or declare prompt mode and provision the host connection "
                "with the campaign environment before launching.",
            )
            # pragma: no mutate end
        raise subprocess.CalledProcessError(
            completed.returncode,
            command,
            output=output,
        )
    session_id = _session_id(output)
    if spec.initial_prompt:
        if session_id is None:
            raise RuntimeError(
                "KnowOp did not return a session id for initial prompt delivery",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        trax = spec.trax or spec.knowop.with_name("trax")
        output += _checked(
            spec,
            [
                str(trax),
                *_profile(spec, needed="initial prompt delivery"),
                "send",
                f"Agent#{session_id}",
                spec.initial_prompt,
            ],
            log_path=log_path,
            logged=output,
        )
    if spec.wait:
        if session_id is None:
            raise RuntimeError(
                "KnowOp cannot wait without a session id",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        try:
            _wait_for_session(spec, session_id=session_id, log_path=log_path, logged=output)
        except subprocess.TimeoutExpired as error:
            session_log = _download_session(
                spec,
                session_id=session_id,
                destination=log_path.with_name(f"{log_path.stem}.session.jsonl"),
            )
            stopped = _run(
                spec,
                [str(spec.knowop), *_profile(spec), "run", "--stop", session_id],
                timeout=30,
            )
            log_path.write_bytes(
                f"{output}\n{stopped.stdout + stopped.stderr}".encode(),
            )
            raise KnowOpExecutionTimeout(
                f"KnowOp session {session_id} exceeded {spec.timeout_seconds}s "
                "and was stopped",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
                session_id=session_id,
                session_log=session_log,
            ) from error
    return KnowOpRunResult(
        session_id=session_id,
        command=tuple(command),
        returncode=completed.returncode,
        log_path=log_path,
        waited=spec.wait,
    )


def validate_knowop_connection(
    spec: KnowOpRunSpec,
) -> None:  # pragma: no cover -- live KnowOp launch boundary.
    """Fail before launch when the selected native host is offline.

    It asks KnowOp's status command rather than reimplementing KnowOp's host
    registry or connection protocol.

    Args:
      spec: The launch; its host, or else the current computer, must be online.

    Raises:
      KnowOpDeploymentError: If the status command fails or the host is offline.

    """
    result = _run(spec, [str(spec.knowop), *_profile(spec), "status"])
    output = result.stdout + result.stderr
    if result.returncode:
        raise KnowOpDeploymentError(
            f"KnowOp status failed before session launch: {output.strip()}",
        )
    if spec.host:
        if not _host_online(output, spec.host):
            raise KnowOpDeploymentError(
                f"KnowOp host {spec.host!r} is not online; "
                "connect the approved host first",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
    elif not re.search(
        r"^host:\s+\S+\s+online.*\(this computer\)",
        output,
        re.MULTILINE,
    ):
        raise KnowOpDeploymentError(
            "KnowOp has no online current host; connect the approved computer first",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
        )


def _profile(spec: KnowOpRunSpec, *, needed: str = "") -> tuple[str, ...]:
    """Return ``--profile NAME``, required when ``needed`` names a purpose."""
    if spec.profile:
        return ("--profile", spec.profile)
    if needed:
        raise ValueError(f"KnowOp profile is required for {needed}")
    return ()


def _session_id(output: str) -> str | None:
    """Return the first session UUID KnowOp printed, if any."""
    found = re.search(
        r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}"
        r"-[0-9a-fA-F]{12}\b",
        output,
    )
    return None if found is None else found.group(0)


def _host_online(output: str, host: str) -> bool:
    """Return whether KnowOp's status lists ``host`` online."""
    return (
        re.search(
            rf"^host:\s+{re.escape(host)}\s+online(?:,|\s|$)",
            output,
            re.MULTILINE,
        )
        is not None
    )


def _run(
    spec: KnowOpRunSpec,
    command: list[str],
    *,
    timeout: float | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run one KnowOp command in the spec's folder and launcher environment."""
    return subprocess.run(  # noqa: S603 -- The argv is the KnowOp CLI's own.
        command,
        cwd=spec.cwd,
        env=dict(os.environ if spec.environment is None else spec.environment),
        capture_output=True,
        text=True,
        timeout=spec.timeout_seconds if timeout is None else timeout,
        check=False,
    )


def _wait_for_session(
    spec: KnowOpRunSpec,
    *,
    session_id: str,
    log_path: Path,
    logged: str,
) -> None:
    """Wait until KnowOp status no longer lists the session as a live run."""
    prefix = session_id[:8]
    deadline = (
        None
        if spec.timeout_seconds is None
        else time.monotonic() + spec.timeout_seconds
    )
    output = logged
    while True:
        remaining = None if deadline is None else max(0.1, deadline - time.monotonic())
        completed = _run(
            spec,
            [str(spec.knowop), *_profile(spec, needed="waiting for a session"), "status"],
            timeout=remaining,
        )
        chunk = completed.stdout + completed.stderr
        output += chunk
        log_path.write_bytes(output.encode())
        if completed.returncode:
            raise subprocess.CalledProcessError(
                completed.returncode,
                completed.args,
                output=output,
            )
        if re.search(rf"run:\s+{re.escape(prefix)}\b", chunk) is None:
            return
        if _session_ended(spec, session_id):
            return
        if deadline is not None and time.monotonic() >= deadline:
            raise subprocess.TimeoutExpired(completed.args, spec.timeout_seconds or 0)
        time.sleep(1.0)


def _session_ended(spec: KnowOpRunSpec, session_id: str) -> bool:
    """Return whether the downloaded session journal already ended."""
    destination = Path("/tmp") / f"knowop-session-{session_id}.jsonl"
    journal = _download_session(spec, session_id=session_id, destination=destination)
    if journal is None or not journal.is_file():
        return False
    try:
        lines = [line for line in journal.read_text(encoding="utf-8").splitlines() if line]
    except OSError:
        return False
    if not lines:
        return False
    last = lines[-1]
    return "message_ended" in last or '"outcome": "answered"' in last


def _checked(
    spec: KnowOpRunSpec,
    command: list[str],
    *,
    log_path: Path,
    logged: str,
) -> str:
    """Run a follow-up command, append its output to the log, and require success."""
    completed = _run(spec, command)
    output = completed.stdout + completed.stderr
    log_path.write_bytes((logged + output).encode())
    if completed.returncode:
        raise subprocess.CalledProcessError(
            completed.returncode,
            command,
            output=logged + output,
        )
    return output


# KnowOp may fail before creating a session when the network or DNS briefly drops. A
# launch that printed a session id, or failed for any other reason, is never retried, so
# a created session is never duplicated.
def _launch(
    spec: KnowOpRunSpec,
    command: list[str],
) -> subprocess.CompletedProcess[str]:
    """Run ``knowop run``, retrying only a pre-session transport failure."""
    for _ in range(spec.launch_attempts - 1):
        completed = _launch_once(spec, command)
        output = completed.stdout + completed.stderr
        if (
            completed.returncode == 0
            or _session_id(output) is not None
            or not _is_transient_transport_error(output)
        ):
            return completed
        time.sleep(spec.launch_retry_delay_seconds)
    return _launch_once(spec, command)


def _launch_once(
    spec: KnowOpRunSpec,
    command: list[str],
) -> subprocess.CompletedProcess[str]:
    """Run ``knowop run`` once, reporting a timeout as a launch timeout."""
    try:
        return _run(spec, command)
    except subprocess.TimeoutExpired as error:
        raise KnowOpExecutionTimeout(
            f"KnowOp launch exceeded {spec.timeout_seconds}s before returning a session",
        ) from error


def _is_transient_transport_error(output: str) -> bool:
    """Recognize only pre-session connectivity failures as retryable."""
    text = output.lower()
    return any(
        marker in text
        for marker in (
            "temporary failure in name resolution",
            "name or service not known",
            "connection refused",
            "network is unreachable",
            "connecterror",
        )
    )


def _knowop_time_limit(value: str) -> str:
    """Write campaign seconds as KnowOp's ``minutes:seconds``; pass other text on."""
    text = value.strip()
    try:
        seconds = float(text)
    except ValueError:
        return text
    if not seconds.is_integer() or seconds <= 0:
        raise ValueError(f"KnowOp time limit must be positive whole seconds: {value!r}")
    minutes, remainder = divmod(int(seconds), 60)
    return f"{minutes}:{remainder:02d}"


def _download_session(
    spec: KnowOpRunSpec,
    *,
    session_id: str,
    destination: Path,
) -> Path | None:
    """Preserve the native session journal before a timed-out wait is stopped."""
    if not spec.profile:
        return None
    command = [
        *_profile(spec),
        "session",
        "download",
        session_id,
        "-o",
        str(destination),
    ]
    try:
        downloaded = _run(spec, [str(spec.knowop), *command], timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return destination if downloaded.returncode == 0 and destination.is_file() else None


__all__ = [
    "KnowOpDeploymentError",
    "KnowOpExecutionTimeout",
    "KnowOpHostConnection",
    "KnowOpRunResult",
    "KnowOpRunSpec",
    "KnowOpSessionHandle",
    "KnowOpSessionState",
    "run_knowop",
    "validate_knowop_connection",
]


def _await_host(
    process: subprocess.Popen[str],
    handle: BinaryIO,
    *,
    knowop: Path,
    profile: str,
    host: str,
    environment: Mapping[str, str],
    timeout_seconds: float,
    sleep: Callable[[float], None],
) -> bool:
    """Poll KnowOp's status until ``host`` is online; stop the connection if not."""
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise KnowOpDeploymentError(
                f"KnowOp host connection exited; see {handle.name}",
            )
        status = subprocess.run(  # noqa: S603 -- The argv is the KnowOp CLI's own.
            [str(knowop), "--profile", profile, "status"],
            env=dict(environment),
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        if _host_online(status.stdout + status.stderr, host):
            return True
        sleep(0.5)
    process.send_signal(signal.SIGINT)
    process.wait(timeout=10)
    return False
