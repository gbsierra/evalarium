# Evaluation definitions

This directory contains the Configgle definitions for one complete evaluation
and its optional native integration bindings. A/B alternatives are separate
evaluation definitions, not treatment arms nested inside one definition.
Each evaluation runtime may own one Trackinizer `target` and the Trackinizer
lifecycle settings for that evaluation. Native campaign and benchmark
execution remains injected from outside this package.
