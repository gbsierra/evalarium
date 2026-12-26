# Shared support

This directory holds pieces reused by more than one campaign or evaluation.

## Lib

`lib/` contains the small file and JSON helpers reused by campaigns,
benchmarks, and evaluations: `sha256`, `write_json`, `PlainRecord`, and
`plain_dict`.

## Skills download

`skills/` downloads native `SKILL.md` files from GitHub `main` and
installs them for a Sagent session.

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
[`skills/README.md`](../skills/README.md).

Evalarium library skills live in this Gabriel tree:

- [`skills/evalarium/SKILL.md`](../skills/evalarium/SKILL.md) — how to define and edit Evalarium work
- [`skills/evalarium-evaluation/SKILL.md`](../skills/evalarium-evaluation/SKILL.md) — how to launch and compare evaluations
- [`skills/evalarium-record/SKILL.md`](../skills/evalarium-record/SKILL.md) — the outer Evalarium Experiment Sagent records in Trackinizer

`skills/` downloads native skills from the owning GitHub `main` branches
into the operator cache. The default cache is
`~/.cache/rekursiv-ai/evalarium/skills/`. Set `REKURSIV_DATA_DIR` to keep
the same layout under another root. Launch installs the Evalarium library
skills and the evaluation's declared native skills onto the Sagent load
path for that session.

`NATIVE_SKILLS.md` is a catalog of native repository skills. Native skills
remain owned by Sagent, KnowOp, PriML, Trackinizer, or Configgle. Live
campaigns currently ship no campaign `SKILL.md`; recording uses
`evalarium-record`.
