"""KnowOp session placement and lifecycle settings."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import field

from configgle import Fig


class KnowOpRuntime:
    """KnowOp session placement and lifecycle policy."""

    class Config(Fig["KnowOpRuntime"]):
        profile: str = ""
        """KnowOp profile name (e.g. 'alpha.knowop.ai')."""

        host: str = ""
        """Target KnowOp host identifier."""

        placement: str = ""
        """Session placement: empty derives from ``host``; otherwise ``current`` or ``host``."""

        remote_cwd: str = ""
        """Remote working directory for submitted sessions."""

        filesystem_scope: str = ""
        """Filesystem isolation scope declared for the session."""

        network_scope: str = ""
        """Network isolation scope declared for the session."""

        session_environment_mode: str = "prompt"
        """How session environment values are delivered ('prompt' or 'native')."""

        session_environment: MutableMapping[str, str] = field(
            default_factory=dict[str, str],
        )
        """Explicit non-secret variables passed to the remote session."""

        shutdown_grace_seconds: float = 0.0
        """Seconds to wait during graceful session shutdown."""

        connection_check: bool = False
        """Whether to verify the approved KnowOp host before submission."""

        manage_host: bool = False
        """Whether host management is explicitly opted in."""

    def __init__(self, config: Config) -> None:
        if config.session_environment_mode not in {"prompt", "native"}:
            raise ValueError(
                "KnowOp session_environment_mode must be 'prompt' or 'native'",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.placement not in {"", "current", "host"}:
            raise ValueError(
                "KnowOp placement must be empty, 'current', or 'host'",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        if config.shutdown_grace_seconds < 0:
            raise ValueError(
                "shutdown_grace_seconds must not be negative",  # pragma: no mutate[diagnostic-text] -- Error wording is for people.
            )
        self.config = config
        self.profile = config.profile
        self.host = config.host
        self.placement = config.placement

__all__ = ["KnowOpRuntime"]

