# Benchmark manifests and resolved facts

This directory contains the plain benchmark facts loaded from manifests.

`models.py` contains the resolved `ResolvedBenchmark` hierarchy and related
case, provenance, recipe, and suite models. `loaders.py` reads manifest data.
These models are not Configgle definitions; Configgle composition is in
`../definition/`.
