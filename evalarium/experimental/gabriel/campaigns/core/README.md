# Campaign core

`evalarium.experimental.gabriel.campaigns.core` is the shared, domain-neutral engine that loads
`configgle`-backed campaigns and connects autonomous runs to KnowOp. KnowOp
owns the downstream Sagent, Trackinizer, host, and job integrations.

Concrete campaigns live in [`../`](../).
Comparison protocols live in [`../../evals/`](../../evals/).
Native implementations stay in their owning repositories.

The neutral evaluation composition boundary lives in
[`../../evals/core/`](../../evals/core/). Campaign core owns campaign mechanics
and native adapters; it does not own benchmark or evaluation composition.

## Evaluation docstring versus runtime target

The evaluation factory docstring is the human research contract. Launch copies
it onto `Evaluation.Config.doc`. The campaign prompt names the native task and
tells Sagent how to use it. Nothing in campaign core launches a model or
executes PriML; Sagent/KnowOp and domain evaluators retain those
responsibilities.

`Evaluation.Config.runtime.trackinizer.graph` is the Trackinizer destination
for that evaluation. A campaign describes the autonomous procedure and its
prompt; its evaluation owns the research problem and the Trackinizer graph.

## Subpackages

| Package | Responsibility |
| --- | --- |
| [`definition/`](definition/) | Typed `configgle.Fig` definitions for campaigns. |
| [`execution/`](execution/README.md) | KnowOp executor, topology preflight, campaign inputs, and native adapters. |
| [`execution/adapters/`](execution/adapters/README.md) | Thin bridges used by campaign execution, including KnowOp, Sagent, and Trackinizer. |

Top-level CLI modules:
- `python -m evalarium.experimental.gabriel.shared.validation`
- `python -m evalarium.experimental.gabriel.evals.core.execution`

## How a run flows

```text
campaign.py + experiments.py
  → definition/ defines typed configgle factories
  → runtime/local.py binds runtime.local.json overrides
  → execution/executors.py submits the KnowOp session
  → native executor runs the workload and returns ExecutionResult
    → optional eval-owned ResultCollector extracts metrics
  → evals/core/evidence writes a local RunReceipt; Sagent records scientific history in Trackinizer
```

## Quick checks

```bash
python -m evalarium.experimental.gabriel.shared.validation
```

Generic prompt types, rendering, and shared markdown blocks live under
[`../../shared/prompts/`](../../shared/prompts/). Campaign catalogs own
campaign-specific prompt wording.
