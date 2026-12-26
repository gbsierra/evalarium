# Benchmarks

Reusable measurement suites for Rekursiv systems.

## Hierarchy

Every benchmark follows the same 4-level vocabulary:

```text
benchmarks/
  <repo>/                    # 1. Repo     (sagent, trackinizer, wesearch)
    <topic>/                 # 2. Topic    (holistic benchmark: pruning, long_horizon_memory, ...)
      facts.json             #             factual topic, categories, and panels
      configs.py             #             executable Configgle composition
      categories/            # 3. Category (optional capability group inside a topic)
        <category>/
          panels/            # 4. Panel    (one research substrate / source dataset)
            <panel>/
```

- **`core/`** holds the domain-neutral contracts shared by every benchmark
  (definitions, execution, reporting, validation).
- **Large datasets, holdouts, and gold answers** stay outside Git under
  `${REKURSIV_DATA_DIR}` and are referenced via `facts.json` / `acquisition.json`
  + SHA-256 lock files.
- **A/B comparisons** belong in `evals/`, not in this directory.

Concrete benchmarks live beside `core/` in this experimental contribution tree. They
can later be promoted to a stable package after their interfaces have settled.

Each topic's `README.md` should include an **At a glance** table summarizing
its panels, split counts (`development`, `validation`, `holdout`), and rough
cost profile.

The required README fields for repo, topic, category, panel, and case are
in [`DOCUMENTATION.md`](DOCUMENTATION.md). A catalog entry that cannot be
explained from those files is not reusable.
