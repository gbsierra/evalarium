# Campaign definitions

This directory describes a campaign before it runs.

It contains typed Configgle definitions. It does not launch a campaign or
record its results.

The basic flow is:

```text
definition
    → execution
    → evidence
```

Configgle gives these definitions typed fields, defaults, overrides, and
finalization.

## Files

`campaign.py` defines `Campaign`.

It names the campaign and points to its prompts, skills, inputs, workload, and
artifact policy.

`prompts.py` defines `PromptBlock` and `PromptProfile`.

Blocks are small prompt files. A profile composes them into one prompt.

`runtime_config.py` defines runtime settings.

It contains budgets, native targets, and runtime bindings. It describes the
environment. It does not start the process.

`local.py` loads operator-local runtime settings safely. It keeps repository
paths, Python interpreters, host choices, and scratch directories out of the
portable campaign definition.

`problem.py` defines the research objective and candidate boundary used by an
evaluation.

`workload.py` names a native workload. A campaign may provide a default, and an
evaluation may replace it for one run or treatment.

The last two files are here for now because the campaign runtime consumes
them. They may move to `evals/core` after the ownership boundary is finalized.

## Tests

Each definition has a nearby test file:

```text
campaign.py       → campaign_test.py
prompts.py        → prompts_test.py
runtime_config.py → runtime_config_test.py
local.py          → local_test.py
problem.py        → problem_test.py
workload.py       → workload_test.py
```

The tests describe the rules that each definition must enforce.

## Where to go next

Read [`campaign.py`](campaign.py) to see the main definition.

Then read [`../execution/`](../execution/) to see how the definition is run.

Read [`../evidence/`](../evidence/) to see how the result is recorded.
