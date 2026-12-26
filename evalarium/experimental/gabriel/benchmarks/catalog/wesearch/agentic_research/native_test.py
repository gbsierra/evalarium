"""Sidecar tests for loading per-case WCXB page reports."""

from pathlib import Path

from evalarium.experimental.gabriel.benchmarks.catalog.wesearch.agentic_research.native import (
    WcxbEvaluator,
    _page_reports,
    _report_complete,
    _session_report,
)
from evalarium.experimental.gabriel.benchmarks.core.execution.contracts import (
    BenchmarkExecutionResult,
)
from evalarium.experimental.gabriel.benchmarks.core.manifest.facts import (
    BenchmarkCase,
    PanelDefinition,
)


def test_page_reports_keep_malformed_case_files(tmp_path: Path) -> None:
    pages = tmp_path / "wcxb-pages"
    pages.mkdir()
    (pages / "0537.json").write_text(
        '{"case_id": "0537", "main_content": "about "desktop" use"}',
        encoding="utf-8",
    )
    loaded = _page_reports(pages)
    assert loaded["0537"]["raw_output"].startswith('{"case_id": "0537"')


def test_page_reports_load_one_file_per_case(tmp_path: Path) -> None:
    pages = tmp_path / "wcxb-pages"
    pages.mkdir()
    (pages / "2869.json").write_text(
        '{"case_id": "2869", "status": "answered", "main_content": "Git text"}',
        encoding="utf-8",
    )
    loaded = _page_reports(pages)
    assert loaded["2869"]["main_content"] == "Git text"


def test_page_reports_prefer_plain_text_content(tmp_path: Path) -> None:
    pages = tmp_path / "wcxb-pages"
    pages.mkdir()
    (pages / "0537.txt").write_text(
        'home "bookkeeping" (gnucash)',
        encoding="utf-8",
    )
    (pages / "0537.json").write_text(
        '{"case_id": "0537", "status": "answered", "title": "FreeBSD"}',
        encoding="utf-8",
    )
    loaded = _page_reports(pages)
    assert loaded["0537"]["main_content"] == 'home "bookkeeping" (gnucash)'
    assert loaded["0537"]["title"] == "FreeBSD"


def test_page_reports_keep_text_when_metadata_is_missing(tmp_path: Path) -> None:
    pages = tmp_path / "wcxb-pages"
    pages.mkdir()
    (pages / "0537.txt").write_text('home "bookkeeping"', encoding="utf-8")
    loaded = _page_reports(pages)
    assert loaded["0537"]["main_content"] == 'home "bookkeeping"'
    assert "title" not in loaded["0537"]
    assert "status" not in loaded["0537"]


def test_evaluator_rejects_missing_metadata() -> None:
    panel = PanelDefinition(name="wcxb", objective="extract page text")
    case = BenchmarkCase(case_id="0537", panel="wcxb")
    execution = BenchmarkExecutionResult(
        status="incomplete",
        output={
            "cases": [
                {
                    "case_id": "0537",
                    "primary_score": 0.9,
                    "missing_metadata": True,
                },
            ],
        },
    )
    results = WcxbEvaluator(WcxbEvaluator.Config()).evaluate_panel(
        panel=panel,
        cases=(case,),
        execution=execution,
    )
    assert results[0].validity == "invalid"
    assert results[0].failure_reason == "WCXB metadata file is missing"


def test_report_complete_accepts_valid_case_files() -> None:
    case = BenchmarkCase(case_id="0537", panel="wcxb")
    episodes = {
        "0537": {
            "case_id": "0537",
            "status": "answered",
            "title": "FreeBSD",
            "main_content": "forum text",
        },
    }
    scored = [{"case_id": "0537", "primary_score": 0.9}]
    assert _report_complete((case,), episodes, scored)


def test_session_report_prefers_per_case_files(tmp_path: Path) -> None:
    result = tmp_path / "campaign-result.json"
    result.write_text(
        '{"status": "complete", "episodes": [{"case_id": "2869", "path": "x"}]}',
        encoding="utf-8",
    )
    pages = tmp_path / "wcxb-pages"
    pages.mkdir()
    (pages / "2869.json").write_text(
        '{"case_id": "2869", "status": "answered", "main_content": "Git text"}',
        encoding="utf-8",
    )
    report = _session_report(
        {
            "candidate_manifest": {
                "artifacts": {"campaign_result": str(result)},
            },
        },
        {},
    )
    assert report is not None
    episodes = report["episodes"]
    assert isinstance(episodes, list)
    assert episodes[0]["main_content"] == "Git text"


if __name__ == "__main__":
    from evalarium.lib.testing.runner import test_main

    test_main(__file__)
