# Benchmarks

Reusable measurement suites for Rekursiv systems.

## Hierarchy

Every benchmark follows the same 4-level vocabulary:

```text
benchmarks/
  core/                      # domain-neutral measurement library
  catalog/
    <repo>/                  # 1. Repo     (sagent, trackinizer, wesearch)
      configs.py             #             Configgle factories for that repo
      <topic>/               # 2. Topic    (holistic benchmark)
        facts.json           #             factual topic, categories, and panels
        categories/          # 3. Category (capability group inside a topic)
          <category>/
            panels/          # 4. Panel    (one research substrate / source dataset)
              <panel>/
```

- **`core/`** holds the domain-neutral contracts shared by every benchmark
  (definitions, facts, execution, and reports).
- **`catalog/`** holds concrete benchmark suites.
- **Large datasets, holdouts, and gold answers** stay outside Git. The
  default cache is `~/.cache/rekursiv-ai/evalarium/`. Set
  `REKURSIV_DATA_DIR` to override that root. Panels reference those files
  via `facts.json`.
- **A/B comparisons** belong in `evals/`, not in this directory.

Concrete benchmarks can later be promoted to a stable package after their
interfaces have settled.

Each topic's `README.md` should include an **At a glance** table summarizing
its panels, split counts (`development`, `validation`, `holdout`), and rough
cost profile.

The required README fields for repo, topic, category, panel, and case are
in [`DOCUMENTATION.md`](DOCUMENTATION.md). A catalog entry that cannot be
explained from those files is not reusable.
