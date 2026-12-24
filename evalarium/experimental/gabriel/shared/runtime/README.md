# Runtime configuration

This package describes how an evaluation is launched. It does not define the
campaign's research task.

The main path is:

```text
runtime config
    → KnowOp
    → Sagent session
    → Trackinizer or other native tools
```

The modules have separate jobs:

- `budget.py` defines execution budgets.
- `knowop.py` defines KnowOp session settings.
- `sagent.py` defines Sagent model settings.
- `trackinizer.py` defines Trackinizer targets.
- `native.py` defines pinned native checkouts.
- `binding.py` combines the typed runtime settings.
- `local.py` loads machine-specific paths and host choices from a gitignored
  local manifest.

## Current dynamic values

`RuntimeBinding.values` is still an escape hatch for settings that are passed
through the execution plan. Its current users are:

- `time_limit` — the requested KnowOp session limit;
- `timeout_seconds` — how long the launcher waits for completion;
- `cwd` and `launcher_cwd` — local launch locations;
- `knowop`, `trax`, and `submit_only` — launcher overrides;
- `result_path` — a result location consumed by an evaluation collector;
- `priml_repo` and `priml_python` — local native paths used by the graph
  contamination evaluation;
- arbitrary evaluation values such as `mode`.

KnowOp profile, host, placement, and remote working directory are typed fields
on `KnowOpRuntime`; they are not dynamic values. The remaining dynamic values
are kept temporarily for compatibility and treatment overrides. The next
cleanup should move each remaining value to its real owner, then remove only
values that no longer have a consumer.

Campaigns provide prompts and research instructions. Evaluations select
treatments and runtime settings. This package only provides the execution
configuration both sides need.
