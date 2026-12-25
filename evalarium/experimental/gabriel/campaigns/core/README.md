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

## Evaluation objective versus runtime target

The evaluation owns its research question through `Evaluation.Config.objective`.
The campaign prompt names the native task and tells Sagent how to use it.
Nothing in campaign core launches a model or executes PriML; Sagent/KnowOp and
domain evaluators retain those responsibilities.

`Evaluation.Config.target` is the Trackinizer destination for that evaluation.
A campaign describes the autonomous procedure and its prompt; its evaluation
owns the research problem and the Trackinizer target.

## Subpackages

| Package | Responsibility |
| --- | --- |
| [`definition/`](definition/) | Typed `configgle.Fig` definitions for campaigns. |
| [`execution/runtime/`](execution/runtime/) | Execution engine (`executors.py`), CLI launcher (`launch.py`), and `ExecutionResult`. |
| [`execution/adapters/`](execution/adapters/README.md) | Thin bridges used by campaign execution, including KnowOp, Sagent, and Trackinizer. |
| [`evidence/`](evidence/) | Local run receipts. |

Top-level CLI modules:
- `python -m evalarium.experimental.gabriel.shared.validation`
- `python -m evalarium.experimental.gabriel.campaigns.core.execution.runtime`

## How a run flows

```text
campaign.py + experiments.py
  → definition/ defines typed configgle factories
  → runtime/local.py binds runtime.local.json overrides
  → execution/runtime/executors.py resolves budget, prompts, and target lifecycle
  → native executor runs the workload and returns ExecutionResult
    → optional eval-owned ResultCollector extracts metrics
  → evidence/ writes a local RunReceipt; Sagent records scientific history in Trackinizer
```

## Quick checks

```bash
python -m evalarium.experimental.gabriel.shared.validation
```

Generic prompt types, rendering, shared profiles, and shared markdown blocks
live under [`../../shared/prompts/`](../../shared/prompts/). Campaign catalogs
own campaign-specific prompt wording.
