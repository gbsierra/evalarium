# Shared support

This directory holds pieces reused by more than one campaign or evaluation.

## Lib

`lib/` contains the small file and JSON helpers reused by campaigns,
benchmarks, and evaluations: `sha256`, `write_json`, `PlainRecord`, and
`plain_dict`.

## Prompts

`prompts/definition/` contains the generic `Prompt` and `PromptBlock` types.
`prompts/` also contains the renderer and markdown blocks reused across
campaigns and evaluations. Campaign and evaluation catalogs still own their
own wording. A prompt block is usually a named markdown path.
`PromptBlock` is used when a block needs a non-default separator.

## Runtime

`runtime/definition/` contains the Configgle launch settings an evaluation
declares: KnowOp, Sagent, native checkouts, budgets, Trackinizer targets,
Trackinizer restore, export, and local deployment, and the evaluation runtime that
nests them. `runtime/local.py` loads machine-specific paths from a gitignored
local manifest.

## Validation

`validation/` is the repository CLI that builds every Configgle factory and
loads benchmark manifests:

```bash
python -m evalarium.experimental.gabriel.shared.validation
```

## Skills

Skill layers and ownership are described in
[`docs/SKILLS.md`](../../../../docs/SKILLS.md).

Evalarium library skills live at the repository root:

- [`docs/SKILL.md`](../../../../docs/SKILL.md) — how to define and edit Evalarium work
- [`docs/skills/evaluation/SKILL.md`](../../../../docs/skills/evaluation/SKILL.md) — how to launch and compare evaluations
- [`docs/skills/record/SKILL.md`](../../../../docs/skills/record/SKILL.md) — the outer Evalarium Experiment Sagent records in Trackinizer

`NATIVE_SKILLS.md` is a catalog of native repository skills. It is documentation, not
a runtime `SKILL.md` supplied to a campaign. Native skills remain owned by
Sagent, KnowOp, PriML, Trackinizer, or Evalarium. Live campaigns currently
ship no campaign `SKILL.md`; recording uses `evalarium-record`.
