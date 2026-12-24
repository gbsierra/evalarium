"""Trackinizer service and graph targets."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import shlex

from configgle import Fig

from evalarium.lib.userdirs import relocated_base_dir_variables


class TrackinizerTarget:
    """Configuration for one isolated Trackinizer server/graph target."""

    class Config(Fig["TrackinizerTarget"]):
        name: str = ""
        """Logical target identifier (e.g. 'baseline', 'systemone')."""

        command: tuple[str, ...] = ()
        """Command tuple invoking the Trackinizer server binary."""

        trax_command: tuple[str, ...] = ()
        """Command tuple invoking the trax CLI binary."""

        trax_environment_unset: tuple[str, ...] = ()
        """Environment variable names cleared before running trax."""

        database_args: tuple[str, ...] = ()
        """Extra database flags passed to Trackinizer (e.g. pglite datadir)."""

        profile: str = ""
        """Named trax profile selected for authenticated calls."""

        url: str = ""
        """HTTP endpoint URL for the Trackinizer server."""

        graph: str = ""
        """Durable graph identifier isolating runs across treatments."""

        auth_mode: str = ""
        """Authentication mode expected by the target server ('' = unset)."""

        repository: Path | None = None
        """Path to the Trackinizer repository checkout."""

        revision: str | None = None
        """Pinned Trackinizer git revision."""

        source_branch: str | None = None
        """Optional expected Trackinizer git branch name."""

        capabilities: tuple[str, ...] = ()
        """Declared native Trackinizer lifecycle capabilities."""

        home: Path | None = None
        """Folder whose config directory holds this target's isolated trax profiles."""

        service_key_name: str = ""
        """Optional service key name for authenticated targets."""

        service_key_dir: Path | None = None
        """Optional directory holding service keys for authenticated targets."""

        start_server: bool = False
        """Whether the lifecycle adapter owns server startup and shutdown."""

        allow_dirty: bool = False
        """Whether a dirty Trackinizer checkout is permitted."""

        isolate_datadir_per_run: bool = False
        """Whether each run receives a dedicated database directory."""

        readiness_kind: str = ""
        """Optional entity kind checked by the readiness gate."""

        readiness_min_rows: int = 0
        """Minimum row count required for the readiness gate to pass."""

        initial_export: Path | None = None
        """Optional immutable graph export restored before server start."""

        final_export: bool = False
        """Whether to export the final graph after execution completes."""

        deployment: Callable[[], object] | None = None
        """Optional native deployment factory supplied by an owning eval."""

    def __init__(self, config: Config) -> None:
        if not config.name.strip():
            raise ValueError(
                "Trackinizer target name must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.readiness_min_rows < 0:
            raise ValueError(
                "readiness_min_rows must not be negative",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        for field_name, path in (
            ("repository", config.repository),
            ("home", config.home),
            ("service_key_dir", config.service_key_dir),
        ):
            if path is not None and not path.is_absolute():
                raise ValueError(f"Trackinizer {field_name} path must be absolute")
        if config.revision is not None and not config.revision.strip():
            raise ValueError(
                "Trackinizer revision must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.auth_mode not in {"", "authenticated", "no-auth"}:
            raise ValueError(
                "Trackinizer auth_mode must be 'authenticated' or 'no-auth'",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if any(not item for item in config.trax_command):
            raise ValueError(
                "Trackinizer trax command must not contain empty arguments",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if any(not item or "=" in item for item in config.trax_environment_unset):
            raise ValueError(
                "Trackinizer trax environment names must be non-empty names",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.readiness_kind and not config.readiness_kind.strip():
            raise ValueError(
                "Trackinizer readiness_kind must not be empty",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.config = config
        self.name = config.name
        self.command = config.command
        self.trax_command = config.trax_command
        self.trax_environment_unset = config.trax_environment_unset
        self.database_args = config.database_args
        self.profile = config.profile
        self.url = config.url
        self.graph = config.graph
        self.auth_mode = config.auth_mode
        self.repository = config.repository
        self.revision = config.revision
        self.source_branch = config.source_branch
        self.capabilities = config.capabilities
        self.home = config.home
        self.service_key_name = config.service_key_name
        self.service_key_dir = config.service_key_dir
        self.start_server = config.start_server
        self.allow_dirty = config.allow_dirty
        self.isolate_datadir_per_run = config.isolate_datadir_per_run
        self.readiness_kind = config.readiness_kind
        self.readiness_min_rows = config.readiness_min_rows
        self.initial_export = config.initial_export
        self.final_export = config.final_export
        self.deployment = config.deployment

    def trax_invocation(self) -> str:
        """Return a shell-safe command for the selected native ``trax`` client.

        Returns:
          command: ``env`` clearing the unset variables and setting
            ``execution_environment``, then the trax command.

        """
        command = self.trax_command or self.command or ("trax",)
        unset = [arg for name in self.trax_environment_unset for arg in ("-u", name)]
        assignments = [
            f"{name}={value}" for name, value in self.execution_environment().items()
        ]
        return shlex.join(["env", *unset, *assignments, *command])

    def identity(self) -> tuple[object, ...]:
        """Return the durable identity used to distinguish graph targets.

        Returns:
          identity: The database arguments, profile, URL, graph, and auth mode.

        """
        return (self.database_args, self.profile, self.url, self.graph, self.auth_mode)

    def endpoint_url(self) -> str:
        """Expose the target endpoint URL.

        Returns:
          url: The server's URL; empty when unset.

        """
        return self.url

    def execution_context(self) -> dict[str, str]:
        """Return target values for instructions and receipts.

        Returns:
          context: Each set target value under a human-readable label, and the
            trax invocation.

        """
        values: dict[str, str] = {}
        if self.repository is not None:
            values["Trackinizer source"] = str(self.repository)
        if self.profile:
            values["active graph profile"] = self.profile
        if self.url:
            values["Trackinizer URL"] = self.url
        if self.graph:
            values["graph target"] = self.graph
        if self.auth_mode:
            values["Trackinizer auth mode"] = self.auth_mode
        if self.home is not None:
            values["Trackinizer home"] = str(self.home)
        if self.readiness_kind:
            values["Trackinizer readiness probe"] = (
                f"{self.readiness_kind} >= {self.readiness_min_rows} rows"
            )
        values["Trax executable"] = self.trax_invocation()
        return values

    def execution_environment(self) -> dict[str, str]:
        """Return the selected target's non-secret client environment.

        Returns:
          environment: The config directory under ``home``, and the URL,
            profile, and service key file, each when set.

        """
        values = (
            {}
            if self.home is None
            else relocated_base_dir_variables(self.home, bases=("config",))
        )
        if self.url:
            values["TRACKINIZER_URL"] = self.url
        if self.profile:
            values["TRACKINIZER_PROFILE"] = self.profile
        if self.service_key_dir is not None and self.service_key_name:
            values["TRACKINIZER_TOKEN_FILE"] = str(
                self.service_key_dir / self.service_key_name,
            )
        return values

    def secret_execution_environment(self) -> dict[str, str]:
        """Return secrets needed to connect a native worker, without logging them.

        Returns:
          environment: ``TRACKINIZER_TOKEN`` from the service key, if one is set.

        Raises:
          RuntimeError: If the set service key is missing or empty.

        """
        if self.service_key_dir is None or not self.service_key_name:
            return {}
        path = self.service_key_dir / self.service_key_name
        if not path.is_file():
            raise RuntimeError(f"Trackinizer service key was not created: {path}")
        token = path.read_bytes().decode().strip()
        if not token:
            raise RuntimeError(f"Trackinizer service key is empty: {path}")
        return {"TRACKINIZER_TOKEN": token}

__all__ = ["TrackinizerTarget"]

