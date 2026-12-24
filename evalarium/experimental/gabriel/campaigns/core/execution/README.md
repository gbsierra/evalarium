# Campaign execution

This package turns an Evalarium evaluation into a real campaign run.

The normal path is:

```text
Evaluation
    → KnowOp
    → Sagent
    → native research tools
    → artifacts and evidence
    → Evaluation receipt
```

Evalarium owns the evaluation protocol. It selects the campaign, workload,
treatment, runtime, and collector.

KnowOp owns session submission and host placement. Sagent owns the agent loop.
The agent may use PriML, Trackinizer, or other tools during the campaign. Those
repositories remain the owners of their own behavior.

## Directories

### `adapters/`

Thin boundaries to native tools.

- `adapters/knowop/session.py` submits and monitors Sagent sessions through KnowOp.
- `adapters/trackinizer/lifecycle.py` coordinates Trackinizer lifecycle and evidence operations.
- `adapters/trackinizer/deployment.py` starts and stops a local Trackinizer server.

### `runtime/`

Evaluation orchestration and execution support.

- `launch.py` is the command-line entrypoint.
- `executors.py` connects an evaluation to KnowOp and Trackinizer.
- `lifecycle.py` runs target phases such as preparation and artifact
  collection.
- `capabilities.py` defines the lifecycle protocols.
- `results.py` normalizes native outcomes into an Evalarium result and receipt.
- `native_runtime.py` validates pinned checkouts and interpreters.
- `preflight.py` validates execution topology.

## Ownership rule

Execution coordinates native systems. It must not reimplement them.

PriML owns ML experiment semantics. Trackinizer owns graph and evidence
semantics. Sagent owns agent behavior. KnowOp owns session transport. Evalarium
records how the campaign was configured, what was submitted, and what evidence
was returned.
