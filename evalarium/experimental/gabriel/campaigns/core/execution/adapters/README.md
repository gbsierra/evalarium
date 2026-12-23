# Campaign adapters

Adapters translate Evalarium requests into native tools. They do not reimplement
those tools.

The primary campaign adapter is `knowop.py`:

```text
Evalarium evaluation → KnowOp → Sagent session
```

The agent may then use PriML, Trackinizer, or other native tools. The adapters
below support that campaign boundary and preserve native ownership.

- `knowop.py` submits Sagent sessions through KnowOp and captures session facts.
- `knowop_gpu_preflight.py` checks a KnowOp host before spending campaign
  budget.
- `trackinizer.py` coordinates Trackinizer setup, inspection, restoration, and
  artifact collection when an evaluation requests those phases.
- `trackinizer_deployment.py` manages only a local Trackinizer process.
- `sagent.py` contains a small helper for native Sagent arguments. Sagent's
  agent loop remains in the Sagent repository.
- `priml.py` supports a direct PriML launch. It is an alternate execution path,
  not the normal KnowOp-mediated campaign path.

Native implementations remain in their owning repositories. Evaluation-specific
collectors belong under the evaluation that uses them.
