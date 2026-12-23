# Campaign core

`evalarium.experimental.gabriel.campaigns.core` is the shared, domain-neutral engine that loads
`configgle`-backed campaigns and connects autonomous runs to KnowOp. KnowOp
owns the downstream Sagent, Trackinizer, host, and job integrations. Campaign
core produces standardized run receipts and reports.

Concrete campaigns live in [`../`](../).
Comparison protocols live in [`../../evals/`](../../evals/).
Native implementations stay in their owning repositories.

The neutral evaluation composition boundary lives in
[`../../evals/core/`](../../evals/core/). Campaign core owns campaign mechanics
and native adapters; it does not own benchmark or evaluation composition.

## Research problem versus runtime target

`ResearchProblem` is the reusable contract for what an evaluation is trying to
search or improve: its objective, candidate space, mutable paths, evaluator,
and primary metric. `CampaignWorkload` separately names an optional native
evaluator or experiment. Neither object launches a model or executes PriML;
Sagent/KnowOp and domain evaluators retain those responsibilities.

Campaign-backed evaluations must declare their `ResearchProblem` explicitly.
There is no implicit objective or workload adaptation from campaign metadata.

`TrackinizerTarget` remains a runtime destination for session placement and
observability. These are intentionally separate concepts. A campaign describes
the autonomous procedure; its evaluation explicitly selects the research
problem and optional native workload.

## Subpackages

| Package | Responsibility |
| --- | --- |
| [`definition/`](definition/) | Typed `configgle.Fig` definitions for campaigns, prompts, local runtimes, and native runtime bindings. |
| [`execution/runtime/`](execution/runtime/) | Execution engine (`executors.py`), CLI launcher (`launch.py`), and `ExecutionResult`. |
| [`execution/adapters/`](execution/adapters/README.md) | Thin bridges used by campaign execution, including KnowOp, PriML, Sagent, and Trackinizer. |
| [`evidence/`](evidence/) | Run receipts, references, artifact hashing, input verification, and git revision capture. |

Top-level CLI modules:
- `python -m evalarium.experimental.gabriel.validation`
- `python -m evalarium.experimental.gabriel.campaigns.core.execution.runtime`

## How a run flows

```text
campaign.py + experiments.py
  → definition/ defines typed configgle factories
  → definition/local.py binds runtime.local.json overrides
  → execution/runtime/executors.py resolves budget, prompts, and target lifecycle
  → native executor runs the workload and returns ExecutionResult
    → optional eval-owned ResultCollector extracts metrics
  → evidence/ writes RunReceipt; evals.core.reporting compares treatment receipts
```

## Quick checks

```bash
python -m evalarium.experimental.gabriel.validation
```
