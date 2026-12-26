# Evaluation definitions

This directory contains the Configgle definition for optional native
integration bindings used by a complete evaluation. A/B alternatives are
separate evaluation definitions, not treatment arms nested inside one
definition. Each evaluation runtime may own one Trackinizer graph and the
Trackinizer restore, export, and deployment settings for that graph. Native
campaign and benchmark execution remains injected from outside this package.
