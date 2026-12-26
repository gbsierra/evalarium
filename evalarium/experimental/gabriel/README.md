This directory contains Evalarium campaigns, benchmarks, and
evaluations.

## Layout

```text
campaigns/
  core/          reusable campaign mechanics and native backend
  catalog/       concrete campaigns
benchmarks/
  core/          reusable benchmark definitions, facts, execution, and reports
  catalog/       concrete benchmark suites
evals/
  core/          evaluation composition, prepared runs, receipts, comparisons
  catalog/       concrete evaluation protocols
shared/
  lib/           shared file and JSON helpers
  runtime/       shared launch/runtime configuration
  prompts/       shared prompt assets
  validation/    factory and manifest validation
  skills/        native skill download and session provision
skills/          Evalarium library skills
```

## Ownership

- `campaigns/` defines reusable autonomous procedures.
- `benchmarks/` defines reusable measurement suites.
- `evals/` composes campaigns and/or benchmarks, keeps local receipts for
  measurement and comparison, and relies on Sagent to record scientific
  history in Trackinizer.
- `shared/` holds reusable helpers, launch settings, prompts, validation,
  and native skill download. Validation checks that Configgle factories and
  benchmark manifests build without launching expensive workloads.
- `skills/` holds the Evalarium library skills.

The core packages are Evalarium-specific experimental building blocks. They do
not define PriML, Sagent, KnowOp, or Trackinizer; those systems remain owners of
their native execution and data models.

Agents using or editing this tree should invoke the Evalarium skills in
[`skills/evalarium/SKILL.md`](skills/evalarium/SKILL.md),
[`skills/evalarium-evaluation/SKILL.md`](skills/evalarium-evaluation/SKILL.md),
and [`skills/evalarium-record/SKILL.md`](skills/evalarium-record/SKILL.md).

## Checks

```bash
python -m evalarium.experimental.gabriel.shared.validation
pytest evalarium/experimental/gabriel
```
