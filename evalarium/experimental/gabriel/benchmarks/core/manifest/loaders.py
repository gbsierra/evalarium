"""Load factual benchmark manifests into the resolved model types."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from treekle import PlainTree, from_plain, json_loads

from evalarium.experimental.gabriel.benchmarks.core.manifest.models import (
    CaseManifest,
    PanelDefinition,
    ProvenanceEntry,
    ResolvedBenchmark,
)


if TYPE_CHECKING:
    from evalarium.experimental.gabriel.benchmarks.core.definition.benchmark import (
        Benchmark,
    )


type Manifest = Mapping[str, PlainTree]
"""A JSON manifest root."""


def load_benchmark(path: Path) -> ResolvedBenchmark:
    """Load a factual benchmark from ``facts.json``.

    Args:
      path: Benchmark facts path.

    Returns:
      benchmark: The resolved topic, with panels taken from its categories
        when categories are present.

    """
    path = path.expanduser().resolve()
    payload = _prepare_benchmark(_read_mapping(path), path)
    benchmark = from_plain(payload, ResolvedBenchmark)
    _validate_benchmark(benchmark)
    return benchmark


def load_benchmark_from_config(topic: Benchmark) -> ResolvedBenchmark:
    """Resolve a Configgle benchmark recipe against its factual manifest.

    Configgle owns adapter bindings. Identity, categories, panels, and
    provenance remain Treekle-loaded facts.

    Args:
      topic: The Configgle topic to materialize.

    Returns:
      benchmark: The factual benchmark named by the recipe.

    Raises:
      ValueError: If the recipe declares no facts path, or a panel binding
        names a panel the facts do not declare.

    """
    if topic.facts is None:
        raise ValueError("benchmark must declare a factual manifest")
    definition = load_benchmark(Path(topic.facts))
    known = {panel.identity for panel in definition.panels} | {
        panel.name for panel in definition.panels
    }
    unknown = sorted(name for name in topic.panels if name not in known)
    if unknown:
        raise ValueError(
            "benchmark binds unknown panels: " + ", ".join(unknown),
        )
    return definition


def load_case_manifest(path: Path) -> CaseManifest:
    """Load a case manifest.

    Args:
      path: Case manifest path.

    Returns:
      manifest: The case sources and their declared denominators.

    """
    manifest = from_plain(_without_schema(_read_mapping(path)), CaseManifest)
    for source in manifest.sources:
        source.__post_init__()
    manifest.__post_init__()
    return manifest


def load_provenance_manifest(path: Path) -> tuple[ProvenanceEntry, ...]:
    """Load provenance entries from a facts file or a provenance list.

    Args:
      path: ``facts.json`` or a JSON provenance document.

    Returns:
      entries: The declared provenance records.

    """
    data = _without_schema(_read_mapping(path))
    raw = data.get("provenance", data.get("entries", ()))
    entries = from_plain(raw, tuple[ProvenanceEntry, ...])
    for entry in entries:
        entry.__post_init__()
    return entries


def _read_mapping(path: Path) -> dict[str, PlainTree]:
    path = path.expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.suffix.lower() != ".json":
        raise ValueError(f"unsupported non-JSON manifest: {path}")
    value = json_loads(path.read_bytes())
    if not isinstance(value, dict):
        raise TypeError(f"manifest root must be a mapping: {path}")
    return from_plain(value, dict[str, PlainTree])


def _prepare_benchmark(data: Manifest, path: Path) -> dict[str, PlainTree]:
    payload = _without_schema(data)
    categories = [
        _prepare_category(item, path)
        for item in _mapping_list(payload.get("categories", ()))
    ]
    if categories:
        payload["categories"] = categories
        payload["panels"] = [
            panel
            for category in categories
            for panel in _mapping_list(category.get("panels", ()))
        ]
    else:
        payload["panels"] = [
            _prepare_panel(item, str(item.get("category", "")), path)
            for item in _mapping_list(payload.get("panels", ()))
        ]
    return payload


def _prepare_category(value: PlainTree, path: Path) -> dict[str, PlainTree]:
    if not isinstance(value, dict):
        raise TypeError("benchmark category must be a mapping")
    category = _without_schema(value)
    name = category.get("name", "")
    category["panels"] = [
        _prepare_panel(item, str(name), path)
        for item in _mapping_list(category.get("panels", ()))
    ]
    return category


def _prepare_panel(
    value: PlainTree,
    category: str,
    path: Path,
) -> dict[str, PlainTree]:
    if not isinstance(value, dict):
        raise TypeError("benchmark panel must be a mapping")
    panel = _without_schema(value)
    if category and not panel.get("category"):
        panel["category"] = category
    panel_name = str(panel.get("name", ""))
    panel["cases"] = [
        _prepare_case(item, panel_name) for item in _case_list(panel.get("cases", ()))
    ]
    panel["manifest_path"] = str(path)
    return panel


def _prepare_case(value: PlainTree, panel: str) -> dict[str, PlainTree]:
    if isinstance(value, str):
        return {"case_id": value, "panel": panel}
    if not isinstance(value, dict):
        raise TypeError("benchmark case must be a mapping or a case id")
    case = _without_schema(value)
    if not case.get("panel"):
        case["panel"] = panel
    return case


def _validate_benchmark(benchmark: ResolvedBenchmark) -> None:
    for entry in benchmark.provenance:
        entry.__post_init__()
    for category in benchmark.categories:
        for panel in category.panels:
            _validate_panel(panel)
        category.__post_init__()
    for panel in benchmark.panels:
        _validate_panel(panel)
    for suite in benchmark.suites:
        suite.__post_init__()
    if benchmark.scorer is not None:
        benchmark.scorer.__post_init__()
    benchmark.__post_init__()


def _validate_panel(panel: PanelDefinition) -> None:
    if panel.substrate is not None:
        panel.substrate.__post_init__()
    for substrate in panel.substrates:
        substrate.__post_init__()
    for case in panel.cases:
        case.__post_init__()
    for metric in panel.metrics:
        metric.__post_init__()
    if panel.recipe is not None:
        panel.recipe.__post_init__()
    for suite in panel.suites:
        suite.__post_init__()
    panel.__post_init__()


def _without_schema(data: Manifest) -> dict[str, PlainTree]:
    return {key: value for key, value in data.items() if key != "schema"}


def _mapping_list(value: PlainTree) -> tuple[dict[str, PlainTree], ...]:
    if value in ((), [], None):
        return ()
    if not isinstance(value, list | tuple):
        raise TypeError("manifest list fields must be lists")
    items: list[dict[str, PlainTree]] = []
    for item in value:
        if not isinstance(item, dict):
            raise TypeError("manifest list entries must be mappings")
        items.append(item)
    return tuple(items)


def _case_list(value: PlainTree) -> tuple[PlainTree, ...]:
    if value in ((), [], None):
        return ()
    if not isinstance(value, list | tuple):
        raise TypeError("panel cases must be a list")
    return tuple(value)


__all__ = [
    "Manifest",
    "load_benchmark",
    "load_benchmark_from_config",
    "load_case_manifest",
    "load_provenance_manifest",
]
