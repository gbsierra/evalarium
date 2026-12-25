# Campaign adapters

Adapters translate Evalarium requests into native tools. They do not reimplement
those tools.

The primary campaign adapter is `knowop/session.py`:

```text
Evalarium evaluation → KnowOp → Sagent session
```

The agent may then use PriML, Trackinizer, or other native tools. The adapters
below support that campaign boundary and preserve native ownership.

- `knowop/session.py` submits Sagent sessions through KnowOp and captures session facts.
- `trackinizer/lifecycle.py` coordinates Trackinizer setup, inspection,
  restoration, and artifact collection when an evaluation requests those phases.
- `trackinizer/deployment.py` starts and stops the local Trackinizer process.

Native implementations remain in their owning repositories. Evaluation-specific
collectors belong under the evaluation that uses them.
