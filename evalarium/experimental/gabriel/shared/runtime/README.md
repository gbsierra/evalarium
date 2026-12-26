# Runtime configuration

This package describes how an evaluation is launched. It does not define the
campaign's research task.

The main path is:

```text
runtime config
    → KnowOp
    → Sagent session
    → Trackinizer or other native tools
```

The modules have separate jobs:

- `definition/execution_budget.py` defines execution budgets, including the
  KnowOp session limit, launcher wait, and Sagent spend cap.
- `definition/knowop_session.py` defines KnowOp session settings.
- `definition/sagent_model.py` defines Sagent model settings.
- `definition/trackinizer_graph.py` defines Trackinizer graph destinations.
- `definition/trackinizer.py` defines the Trackinizer graph,
  restore, export, and readiness settings.
- `definition/trackinizer_deployment.py` defines local Trackinizer bind URL,
  start-vs-attach, and per-run datadir isolation.
- `definition/native_checkout.py` defines pinned native checkouts.
- `definition/evaluation_runtime.py` combines the typed runtime settings,
  including the budget and Trackinizer graph, restore, export, and deployment.
- `local.py` loads machine-specific paths and host choices from a gitignored
  local manifest.

Committed Configgle fields are the ones an evaluation factory declares.
`Trackinizer` holds the graph destination, restore, export, and local deployment.
`TrackinizerGraph` is the nested graph destination. `TrackinizerDeployment`
holds local process placement.
`Evaluation.Config.runtime.trackinizer.graph` is the Trackinizer destination
for that evaluation.
Machine paths, hosts, binaries, and attach-mode URLs stay in the local
manifest and fill the made runtime objects at launch. Extra scalar bindings
belong under `values` and do not join the evaluation tree.

Campaigns provide prompts and research instructions. Evaluations select
runtime settings. This package only provides the execution
configuration both sides need.
