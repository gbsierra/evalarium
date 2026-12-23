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

- `knowop.py` submits and monitors Sagent sessions through KnowOp.
- `knowop_gpu_preflight.py` checks a KnowOp host before spending budget.
- `trackinizer.py` coordinates Trackinizer lifecycle and evidence operations.
- `trackinizer_deployment.py` starts and stops a local Trackinizer server.
- `sagent.py` encodes a small native Sagent command-line argument shape.
- `priml.py` describes and validates a direct PriML launch. This is an
  optional alternate path, not the normal agent-mediated campaign path.

### `runtime/`

Evaluation orchestration and execution support.

- `launch.py` is the command-line entrypoint.
- `executors.py` connects an evaluation to KnowOp or the optional direct PriML
  executor.
- `lifecycle.py` runs target phases such as preparation and artifact
  collection.
- `capabilities.py` defines the lifecycle protocols.
- `results.py` normalizes native outcomes into an Evalarium result and receipt.
- `native_runtime.py` validates pinned checkouts and interpreters.
- `preflight.py` validates execution topology.
- `execution.py` runs the current direct PriML subprocess path.

## Ownership rule

Execution coordinates native systems. It must not reimplement them.

PriML owns ML experiment semantics. Trackinizer owns graph and evidence
semantics. Sagent owns agent behavior. KnowOp owns session transport. Evalarium
records how the campaign was configured, what was submitted, and what evidence
was returned.

The direct PriML executor remains documented until its users are confirmed. It
should not be confused with the primary `KnowOp → Sagent` campaign path.
