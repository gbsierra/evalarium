"""Compatibility exports for the canonical Trackinizer campaign adapter.

Trackinizer lifecycle mechanics belong to campaign execution because they
prepare, inspect, and collect the native target around a campaign run. The
older ``evals.core.adapters.trackinizer`` import path remains available while
callers migrate, but this module contains no second implementation.
"""

from evalarium.experimental.gabriel.campaigns.core.definition.runtime_config import (
    TrackinizerTarget,
)
from evalarium.experimental.gabriel.campaigns.core.execution.adapters.trackinizer import (
    Status,
    TrackinizerLifecycleAdapter,
    export_trackinizer_graph,
    initialize_trackinizer_environment,
    inspect_trackinizer_environment,
    inspect_trackinizer_target,
    probe_trackinizer_server,
    restore_trackinizer_export,
    validate_trackinizer_target,
)
from evalarium.experimental.gabriel.campaigns.core.execution.runtime.executors import (
    build_trackinizer_lifecycle,
)


__all__ = [
    "Status",
    "TrackinizerLifecycleAdapter",
    "TrackinizerTarget",
    "build_trackinizer_lifecycle",
    "export_trackinizer_graph",
    "initialize_trackinizer_environment",
    "inspect_trackinizer_environment",
    "inspect_trackinizer_target",
    "probe_trackinizer_server",
    "restore_trackinizer_export",
    "validate_trackinizer_target",
]
