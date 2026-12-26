# Benchmark manifests and resolved facts

This directory contains the plain benchmark facts loaded from manifests.

`models.py` contains the resolved `ResolvedBenchmark` hierarchy and related
case and provenance models. `loaders.py` reads `facts.json` and `cases.json`
into those models with Treekle. These models are not Configgle definitions;
Configgle composition is in `../definition/`.
