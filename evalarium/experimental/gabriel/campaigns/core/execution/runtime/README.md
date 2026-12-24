# Runtime

This package orchestrates an evaluation after its campaign configuration has
been resolved.

The normal native path is implemented by `KnowOpNativeExecutor`, which submits
a Sagent session through KnowOp. The runtime records the session result and
evaluation evidence. It does not run the Sagent agent loop itself.


## Modules

- `launch.py` is the CLI entrypoint. It resolves an evaluation, applies
  Configgle overrides, runs it, and writes its receipt.
- `executors.py` contains the injected `KnowOpNativeExecutor` backend.
- `lifecycle.py` runs requested target phases such as `preflight`, `prepare`,
  `restore`, `inspect`, and `collect_artifacts`.
- `capabilities.py` defines the optional lifecycle protocols.
- `results.py` normalizes native outcomes into an Evalarium result and receipt.
- `native_runtime.py` checks pinned native checkouts, revisions, interpreters,
  and capabilities.
- `preflight.py` checks KnowOp placement and filesystem/network topology.

The runtime may coordinate native systems, but it does not own their semantics:
KnowOp owns session transport, Sagent owns agent behavior, PriML owns ML
experiments that agents may invoke, and Trackinizer owns its graph and
database.

By default, KnowOp runs wait for terminal session results. `--submit-only` is an
explicit asynchronous mode and is not itself benchmark evidence.
