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

It names the campaign and points to its prompts, skills, inputs, and artifact
policy.

`prompts.py` defines `PromptBlock` and `Prompt`.

Blocks are small prompt files. A profile composes them into one prompt.

`problem.py` defines the research objective and candidate boundary used by an
evaluation.

Runtime settings live in the shared [`shared/runtime/`](../../../shared/runtime/) package.
They are separate because they are used by evaluations and launchers as well as
campaigns.

## Tests

Each definition has a nearby test file:

```text
campaign.py       → campaign_test.py
prompts.py        → prompts_test.py
problem.py        → problem_test.py
```

The tests describe the rules that each definition must enforce.

## Where to go next

Read [`campaign.py`](campaign.py) to see the main definition.

Then read [`../../../shared/runtime/`](../../../shared/runtime/) to see how local execution is
configured.

Read [`../execution/`](../execution/) to see how the definition is run.

Read [`../evidence/`](../evidence/) to see how the result is recorded.
