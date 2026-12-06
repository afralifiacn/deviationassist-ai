"""UI integration tests for pages/5_Report_Management.py using Streamlit AppTest."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from services import database, report_service

PAGE_PATH = str(
    Path(__file__).resolve().parent.parent / "pages" / "5_Report_Management.py"
)
_DB_READERS = ("get_all_deviations", "get_deviation", "get_rca_result")


@pytest.fixture(autouse=True)
def _isolated_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Override database.DEFAULT_DB_PATH dynamically and isolate from real DB."""
    db_path = tmp_path / "test_report_page.db"
    monkeypatch.setattr(database, "DEFAULT_DB_PATH", db_path, raising=False)
    for name in _DB_READERS:
        monkeypatch.delattr(database, name, raising=False)
    return db_path


def test_page_renders_disclaimer_tabs_and_sample_deviations() -> None:
    at = AppTest.from_file(PAGE_PATH, default_timeout=15).run()

    assert not at.exception
    assert at.title[0].value == "Report Management"
    assert any("AI Usage Disclaimer" in w.value for w in at.warning)
    assert len(at.tabs) == 2
    assert at.tabs[0].label == "Create / Save Report"
    assert at.tabs[1].label == "Saved Reports"
    assert at.session_state["selected_deviation_id"] == "DEV-SAMPLE-001"
    assert any("No saved reports found yet" in i.value for i in at.info)


def test_review_checkbox_save_and_view_saved_report_with_pdf(
    _isolated_environment: Path,
) -> None:
    at = AppTest.from_file(PAGE_PATH, default_timeout=15).run()

    at.checkbox(key="report_mock_fallback_DEV-SAMPLE-001").check().run()
    at.checkbox(key="report_review_DEV-SAMPLE-001_incident_summary").check().run()
    save_btn = next(b for b in at.button if b.key == "save_report_btn_DEV-SAMPLE-001")
    save_btn.click().run()

    assert not at.exception
    assert any("Saved report #1" in s.value for s in at.success)

    reports = report_service.list_reports(db_path=_isolated_environment)
    assert len(reports) == 1
    assert reports[0]["status"] == "Draft - Preliminary"
    assert reports[0]["sections"]["incident_summary"]["user_reviewed"] is True
    assert reports[0]["sections"]["corrective_actions"]["user_reviewed"] is False

    assert len(at.dataframe) == 1
    assert len(at.get("download_button")) == 1


def test_database_deviation_and_afra_rca_integration(
    _isolated_environment: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sample_db_dev = {
        "id": 1,
        "title": "Tablet weight variation observed",
        "description": "In-process tablet weights drifted outside +/- 5% target range.",
        "deviation_date": "2026-12-04",
        "category": "Process",
        "severity": "Major",
        "status": "Under Investigation",
        "area_or_equipment": "Tablet Press #3",
        "product_or_batch": "Aspirin 325mg / Batch A-901",
        "immediate_action": "Press stopped and lot quarantined.",
        "created_at": "2026-12-04T09:00:00+00:00",
        "updated_at": "2026-12-04T09:30:00+00:00",
    }
    monkeypatch.setattr(
        database, "get_all_deviations", lambda: [sample_db_dev], raising=False
    )
    monkeypatch.setattr(
        database,
        "get_deviation",
        lambda dev_id: sample_db_dev if dev_id == 1 else None,
        raising=False,
    )

    at = AppTest.from_file(PAGE_PATH, default_timeout=15)
    at.session_state["rca_results"] = {
        "1": {
            "saved": {
                "deviation_id": "1",
                "method": "5 Whys",
                "problem_statement": "Tablet weights exceeded control limit.",
                "whys": [
                    {
                        "step": 1,
                        "question": "Why did tablet weights vary?",
                        "answer": "Feeder paddle speed fluctuated.",
                        "evidence": "Press SCADA log",
                    }
                ],
                "proposed_root_cause": "Feeder drive belt wear.",
                "notes": "Pending maintenance inspection.",
                "status": "Preliminary \u2014 Pending QA Review",
                "is_confirmed": False,
                "reviewed_by_user": True,
                "saved_at": "2026-12-04T10:00:00+00:00",
                "used_investigation_findings": False,
            }
        }
    }
    at.run()

    assert not at.exception
    assert at.checkbox(key="report_review_1_five_whys_analysis").value is True

    save_btn = next(b for b in at.button if b.key == "save_report_btn_1")
    save_btn.click().run()

    assert not at.exception
    reports = report_service.list_reports(deviation_id=1, db_path=_isolated_environment)
    assert len(reports) == 1
    assert reports[0]["deviation_id"] == 1
    assert reports[0]["sections"]["five_whys_analysis"]["source"] == "user_input"
    assert reports[0]["sections"]["five_whys_analysis"]["user_reviewed"] is True
    assert reports[0]["sections"]["five_whys_analysis"]["content"]["proposed_root_cause"] == (
        "Feeder drive belt wear."
    )
    assert len(at.dataframe) == 1
    assert len(at.get("download_button")) == 1
