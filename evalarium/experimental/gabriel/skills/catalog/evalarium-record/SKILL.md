---
name: evalarium-record
description: ALWAYS invoke this skill when Sagent runs an Evalarium campaign or evaluation, or when deciding what Evalarium work to write into Trackinizer. Do not leave the Evalarium scientific record only in a local receipt or in Chat -- invoke first.
---

# evalarium-record

This skill is for Evalarium. It says what Sagent records in Trackinizer
for an Evalarium campaign or evaluation.

Sagent records Evalarium research in Trackinizer the same way it records
PriML work. Evalarium launches, measures, and compares. Sagent writes the
durable scientific record.

Inner native work stays in the owning skills:

- PriML attempts: `priml`
- Experiment fields: `trax` and `trax-experiment`
- Hypotheses: `trax-belief`
- Campaign procedure: the campaign prompt

## 1. Outer Experiment first

At the start of the run, create one native Trackinizer Experiment for this
Evalarium campaign or evaluation.

Record:

- name and objective
- resolved configuration identity
- parent Experiment when this run forks an earlier one
- KnowOp session
- campaigns, benchmarks, or native workload this run composes
- source revision / `CodeChange` when the run executed a specific code
  state

Keep that Experiment `active` until the run ends.

## 2. Link nested native work

PriML attempts, benchmark measurements, and campaign hypotheses are
recorded with their owning skills. Link those native records to the outer
Evalarium Experiment.

Query the updated graph before selecting follow-up work.

## 3. Close the outer Experiment

When the Evalarium run ends, update the outer Experiment with:

- outcome
- declared measurement from the collector or benchmark
- artifact paths
- terminal status: `complete`, or `invalid` / `abandoned` with the reason

Negative results stay on the graph.

## 4. What stays in Evalarium

The local `RunReceipt` remains Evalarium's control record for launch,
measurement, and comparison: status, native ids, artifact paths, metrics,
and config hashes.

Do not copy the Trackinizer graph, Sagent journal, or full config into
that receipt. Collectors write measured metrics. Comparison reads
`receipt.metrics`.

## 5. How to write

When the run is on KnowOp, use KnowOp's authenticated Trackinizer tool
surface (`KnowOp trax.read` / `KnowOp trax.write`). Use the Trax skills
for grammar and field completeness.
