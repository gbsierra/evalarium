# Campaigns

`core/` contains reusable campaign mechanics. Concrete campaigns live under
`catalog/`, so the core remains easy to find as the catalog grows.

Reusable mechanics for bounded autonomous research campaigns.

## Layout

```text
campaigns/
  core/                    # Shared foundation (zero imports from concrete campaigns)
    definition/            # Configgle campaign, prompt, and problem definitions
    execution/runtime/     # Execution orchestration, CLI launch, and preflight
    execution/adapters/    # Thin bridges to KnowOp, Sagent, and Trackinizer
    evidence/              # RunReceipt (Treekle), artifact references, inputs, hashes
```

Concrete campaigns live beside `core/` in this experimental contribution tree. They
can later be promoted to a stable package after their interfaces have settled.

## Design rule

- **Knobs you compose or A/B test** → Python `configgle.Fig` factories under `definition/`.
- **Frozen facts and recorded outcomes** → JSON loaded safely with `treekle.from_plain(..., allow_imports=False)` (no `PyYAML`).
- **Execution mechanics** → plain Python under `execution/runtime/` and `execution/adapters/`.
- **Treatment comparisons** belong in `evals/`, not in this directory.
- **Runtime configuration** belongs in the shared `shared/runtime/` package, not in
  campaign definitions.

## Quick checks

```bash
python -m evalarium.experimental.gabriel.shared.validation
pytest evalarium/experimental/gabriel/campaigns/core
```
