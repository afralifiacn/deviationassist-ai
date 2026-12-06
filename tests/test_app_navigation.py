"""Tests for app.py navigation, the Home page, and the guided workflow components."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from services import database

ROOT = Path(__file__).resolve().parent.parent
APP_PATH = str(ROOT / "app.py")
RCA_PAGE = str(ROOT / "pages" / "3_Root_Cause_Analysis.py")

ACTIVE = {
    "id": 7,
    "title": "Seal temperature excursion",
    "severity": "Critical",
    "status": "Open",
}


@pytest.fixture(autouse=True)
def isolated_db(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    db_file = tmp_path / "navigation_test.db"
    monkeypatch.setattr(database, "DEFAULT_DB_PATH", db_file)
    return db_file


def _sidebar_html(at: AppTest) -> str:
    return " ".join(el.proto.body for el in at.sidebar if type(el).__name__ == "Html")


def test_app_opens_home_with_start_actions_and_statistics() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()

    assert not at.exception
    assert at.title[0].value == "Welcome to DeviationAssist AI"
    assert any(b.label == "Record or select a deviation →" for b in at.button)
    total = next(m for m in at.metric if m.label == "Total Deviations")
    assert int(total.value) > 0


def test_sidebar_prompts_when_no_deviation_selected() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()

    assert "None yet" in _sidebar_html(at)


def test_sidebar_shows_active_investigation_with_progress_and_next_step() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.session_state["selected_deviation_record"] = ACTIVE
    at.session_state["ai_investigation_results"] = {
        "7": {"reviewed_findings": {"reviewed_by_user": True}}
    }
    at.run()

    sidebar = _sidebar_html(at)
    assert "[7] Seal temperature excursion" in sidebar
    assert "da-badge--red" in sidebar  # Critical severity badge
    assert "2 of 5 steps done" in sidebar
    assert at.button(key="sidebar_continue").label == "Continue: Root Cause Analysis →"


def test_step_page_shows_progress_bar_and_back_continue_buttons() -> None:
    database.seed_sample_deviations()
    at = AppTest.from_file(RCA_PAGE, default_timeout=15).run()

    assert not at.exception
    labels = {b.key: b.label for b in at.button}
    assert labels["step_nav_back"] == "← Back: AI Investigation"
    assert labels["step_nav_next"] == "Continue to CAPA Generator →"
    # Current step is shown as a (disabled) chip; the others are clickable.
    assert at.button(key="wf_step_3_current").disabled
    assert not at.button(key="wf_step_4_todo").disabled
    # The deviation selector still exists (folded away) under its original key.
    assert at.selectbox(key="rca_deviation_selector") is not None


def test_saved_rca_marks_step_done_in_progress_bar() -> None:
    at = AppTest.from_file(str(ROOT / "pages" / "4_CAPA_Generator.py"), default_timeout=15)
    at.session_state["selected_deviation_id"] = "7"
    at.session_state["selected_deviation_record"] = ACTIVE
    at.session_state["rca_results"] = {"7": {"saved": {"root_cause": "x"}}}
    at.run()

    keys = {b.key for b in at.button}
    assert "wf_step_3_done" in keys
    assert "wf_step_2_todo" in keys
