# Shared support

This directory holds pieces reused by more than one campaign or evaluation.

## Lib

`lib/` contains small shared utilities reused across packages:
`files.py` (`sha256`, `write_json`), `http.py`, `records.py` (`PlainRecord`,
`plain_dict`), and `native.py` (`git_output`, `checkout_revision`,
`require_capabilities`).

## Prompts

`prompts/prompt.py` contains `Prompt`, `PromptBlock`, and `load_prompts()`.
`prompts/blocks/` contains reusable markdown blocks. Campaign and evaluation
catalogs still own their own wording.

## Runtime

`runtime/` contains the Configgle launch settings an evaluation declares:
`knowop.py`, `sagent.py`, `trackinizer.py`, and `runtime.py`
(`EvaluationRuntime`, `ExecutionBudget`). `runtime/local.py` loads
machine-specific paths from a gitignored local manifest.

## Validation

`validation.py` is the repository CLI that builds every Configgle factory and
loads benchmark manifests:

```bash
python -m evalarium.experimental.gabriel.shared.validation
```

Skill catalog, download, and session install live in
[`../skills/`](../skills/).
