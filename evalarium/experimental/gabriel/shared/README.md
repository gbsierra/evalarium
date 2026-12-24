# Shared experimental assets

This directory contains assets reused by more than one active campaign or
evaluation. It is not campaign core.

## Prompts

`prompts/` contains shared prompt profiles and markdown blocks. The generic
`Prompt` and `PromptBlock` types remain in
`campaigns/core/definition/prompts.py`; this directory contains concrete
wording that has proved reusable across the active experiments.

## Skills

`NATIVE_SKILLS.md` is a catalog of native repository skills. It is documentation, not
a runtime `SKILL.md` supplied to a campaign. Native skills remain owned by
Sagent, KnowOp, PriML, or Trackinizer.
