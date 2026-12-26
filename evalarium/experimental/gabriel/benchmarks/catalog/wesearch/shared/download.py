"""Download only the WeSearch slices needed by the live panels.

Prepared files are written to the operator cache. Raw upstream dumps are
discarded after prepare. Nothing here writes dataset bytes into Git.
"""
# pyright: reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownVariableType=false

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import json
import re

from treekle import json_loads

import httpx

from evalarium.experimental.gabriel.benchmarks.catalog.wesearch.shared.data import (
    data_root,
    iter_jsonl,
    require_memory_headroom,
)


if TYPE_CHECKING:
    from collections.abc import Iterable


class AssetDownloadError(RuntimeError):
    """A needed WeSearch slice could not be downloaded or prepared."""


_WEBMAINBENCH_REPO: Final[str] = "opendatalab/WebMainBench"
_WEBMAINBENCH_REV: Final[str] = "5da0972e9b58d0c7891ae75053ced97c268f52e3"
_WEBMAINBENCH_FILE: Final[str] = "WebMainBench_545.jsonl"
_WEBMAINBENCH_BYTES: Final[int] = 109_097_918
_WCXB_REPO: Final[str] = "murrough-foley/web-content-extraction-benchmark"
_WCXB_REV: Final[str] = "be72432cfa012ac918af47010bf106a2801afeef"
_WCXB_CASES: Final[tuple[str, ...]] = ("2869", "0361", "0537")
_CC_SELECT: Final[re.Pattern[str]] = re.compile(
    r'\s+cc-select=(?:"[^"]*"|\'[^\']*\'|[^\s>]+)',
)
_CATALOG: Final[Path] = Path(__file__).resolve().parents[1]
_WEBMAINBENCH_CASES: Final[Path] = (
    _CATALOG
    / "web_knowledge_access"
    / "categories"
    / "retrieval"
    / "panels"
    / "webmainbench"
    / "cases.json"
)


def ensure_component_assets(component: str) -> None:
    """Download and prepare the live slice for one WeSearch component."""
    _refuse_repo_destination(data_root(component))
    if component == "web_knowledge_access":
        _ensure_webmainbench()
        return
    if component == "agentic_research":
        _ensure_wcxb()
        return
    raise AssetDownloadError(f"unknown WeSearch component: {component}")


def huggingface_url(repo: str, revision: str, path: str) -> str:
    """Return the pinned Hugging Face resolve URL for one dataset file."""
    return f"https://huggingface.co/datasets/{repo}/resolve/{revision}/{path}"


def prepare_webmainbench(
    source: Path,
    destination: Path,
    case_ids: Iterable[str],
) -> None:
    """Write the declared WebMainBench development slice from a source dump."""
    wanted = tuple(dict.fromkeys(str(case_id) for case_id in case_ids))
    if not wanted:
        raise AssetDownloadError("WebMainBench case list is empty")
    remaining = set(wanted)
    inputs_path = destination / "artifacts" / "webmainbench" / "inputs.jsonl"
    gold_path = destination / "artifacts" / "webmainbench" / "dev_val_gt.jsonl"
    inputs_path.parent.mkdir(parents=True, exist_ok=True)
    inputs_tmp = inputs_path.with_suffix(".jsonl.part")
    gold_tmp = gold_path.with_suffix(".jsonl.part")
    with (
        inputs_tmp.open("w", encoding="utf-8") as inputs_handle,
        gold_tmp.open("w", encoding="utf-8") as gold_handle,
    ):
        for row in iter_jsonl(source):
            case_id = str(row.get("track_id") or "")
            if case_id not in remaining:
                continue
            html = str(row.get("html") or row.get("clean_html") or "")
            html = _CC_SELECT.sub("", html)
            meta = row.get("meta") if isinstance(row.get("meta"), dict) else {}
            inputs_handle.write(
                json.dumps(
                    {
                        "track_id": case_id,
                        "split": "dev",
                        "url": str(row.get("url") or ""),
                        "clean_html": html,
                        "meta": meta,
                    },
                    ensure_ascii=False,
                )
                + "\n",
            )
            gold_handle.write(
                json.dumps(
                    {
                        "track_id": case_id,
                        "split": "dev",
                        "groundtruth_content": str(
                            row.get("groundtruth_content") or ""
                        ),
                        "meta": meta,
                    },
                    ensure_ascii=False,
                )
                + "\n",
            )
            remaining.remove(case_id)
            if not remaining:
                break
    if remaining:
        inputs_tmp.unlink(missing_ok=True)
        gold_tmp.unlink(missing_ok=True)
        missing = ", ".join(sorted(remaining)[:5])
        raise AssetDownloadError(
            f"WebMainBench source omitted declared cases: {missing}"
        )
    inputs_tmp.replace(inputs_path)
    gold_tmp.replace(gold_path)


def download_file(url: str, destination: Path) -> None:
    """Stream one public file to ``destination``."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    try:
        with (
            httpx.Client(follow_redirects=True, timeout=120.0) as client,
            client.stream("GET", url) as response,
            partial.open("wb") as handle,
        ):
            response.raise_for_status()
            for chunk in response.iter_bytes():
                handle.write(chunk)
        partial.replace(destination)
    except (httpx.HTTPError, OSError) as error:
        partial.unlink(missing_ok=True)
        raise AssetDownloadError(f"download failed for {url}: {error}") from error


def _ensure_webmainbench() -> None:
    root = data_root("web_knowledge_access")
    inputs_path = root / "artifacts" / "webmainbench" / "inputs.jsonl"
    gold_path = root / "artifacts" / "webmainbench" / "dev_val_gt.jsonl"
    case_ids = _webmainbench_case_ids()
    if _jsonl_has_ids(inputs_path, case_ids) and _jsonl_has_ids(gold_path, case_ids):
        return
    require_memory_headroom(needed_bytes=_WEBMAINBENCH_BYTES)
    raw_path = root / "artifacts" / "webmainbench" / _WEBMAINBENCH_FILE
    download_file(
        huggingface_url(_WEBMAINBENCH_REPO, _WEBMAINBENCH_REV, _WEBMAINBENCH_FILE),
        raw_path,
    )
    try:
        prepare_webmainbench(raw_path, root, case_ids)
    finally:
        raw_path.unlink(missing_ok=True)


def _ensure_wcxb() -> None:
    root = data_root("agentic_research")
    gold_dir = root / "artifacts" / "wcxb" / "dev" / "ground-truth"
    missing = [
        case_id
        for case_id in _WCXB_CASES
        if not _wcxb_gold_ready(gold_dir / f"{case_id}.json")
    ]
    if not missing:
        return
    require_memory_headroom()
    for case_id in missing:
        destination = gold_dir / f"{case_id}.json"
        download_file(
            huggingface_url(
                _WCXB_REPO,
                _WCXB_REV,
                f"dev/ground-truth/{case_id}.json",
            ),
            destination,
        )
        if not _wcxb_gold_ready(destination):
            destination.unlink(missing_ok=True)
            raise AssetDownloadError(f"WCXB gold file is unusable: {case_id}")


def _webmainbench_case_ids() -> tuple[str, ...]:
    payload = json_loads(_WEBMAINBENCH_CASES.read_bytes())
    sources = payload.get("sources") if isinstance(payload, dict) else None
    if not isinstance(sources, list) or not sources:
        raise AssetDownloadError("WebMainBench cases.json has no sources")
    metadata = sources[0].get("metadata") if isinstance(sources[0], dict) else None
    unit_ids = metadata.get("unit_ids") if isinstance(metadata, dict) else None
    if not isinstance(unit_ids, list) or len(unit_ids) != 350:
        raise AssetDownloadError("WebMainBench cases.json must list 350 case IDs")
    return tuple(str(case_id) for case_id in unit_ids)


def _jsonl_has_ids(path: Path, case_ids: Iterable[str]) -> bool:
    if not path.is_file():
        return False
    found = {str(row.get("track_id") or "") for row in iter_jsonl(path)}
    return set(case_ids) <= found


def _wcxb_gold_ready(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        payload = json_loads(path.read_bytes())
    except (OSError, ValueError):
        return False
    truth = payload.get("ground_truth") if isinstance(payload, dict) else None
    return isinstance(truth, dict)


def _refuse_repo_destination(path: Path) -> None:
    repo = _evalarium_root()
    if repo is None:
        return
    try:
        path.resolve().relative_to(repo)
    except ValueError:
        return
    raise AssetDownloadError(
        "downloaded WeSearch assets must stay outside the Evalarium checkout",
    )


def _evalarium_root() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").is_file() and (parent / ".git").exists():
            return parent
    return None


__all__ = [
    "AssetDownloadError",
    "download_file",
    "ensure_component_assets",
    "huggingface_url",
    "prepare_webmainbench",
]
