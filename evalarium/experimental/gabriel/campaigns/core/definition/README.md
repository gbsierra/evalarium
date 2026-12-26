# Campaign definitions

This directory describes a campaign before it runs.

It contains typed Configgle definitions. It does not launch a campaign or
record its results.

The basic flow is:

```text
definition
    → evaluation launch
    → campaign execution
```

Configgle gives these definitions typed fields, defaults, overrides, and
finalization.

## Files

`campaign.py` defines `Campaign`.

It names the campaign and points to its prompts, skills, inputs, and artifact
policy.

`Campaign.Config.prompt` uses the generic `Prompt` type from
[`../../../shared/prompts/definition/`](../../../shared/prompts/definition/).

Runtime settings live in the shared [`shared/runtime/definition/`](../../../shared/runtime/definition/) package.
They are separate because they are used by evaluations and launchers as well as
campaigns.

## Tests

Each definition has a nearby test file:

```text
campaign.py       → campaign_test.py
```

The tests describe the rules that each definition must enforce.

## Where to go next

Read [`campaign.py`](campaign.py) to see the main definition.

Then read [`../../../shared/runtime/`](../../../shared/runtime/) to see how local execution is
configured.

Read [`../execution/`](../execution/) to see the KnowOp campaign backend.

Read [`../../../evals/core/`](../../../evals/core/) to see evaluation launch
and the local control receipt. Scientific history is recorded by Sagent in
Trackinizer.
