"""Smoke tests for app.py navigation and the Dashboard home page."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from services import database

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture(autouse=True)
def isolated_db(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    db_file = tmp_path / "navigation_test.db"
    monkeypatch.setattr(database, "DEFAULT_DB_PATH", db_file)
    return db_file


def test_app_opens_dashboard_with_seeded_metrics() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()

    assert not at.exception
    assert at.title[0].value == "Dashboard"
    total = next(m for m in at.metric if m.label == "Total Deviations")
    assert int(total.value) > 0


def test_sidebar_shows_active_deviation_once_selected() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.session_state["selected_deviation_record"] = {
        "id": 7,
        "title": "Seal temperature excursion",
        "severity": "Critical",
        "status": "Open",
    }
    at.run()

    assert not at.exception
    sidebar_html = " ".join(el.proto.body for el in at.sidebar if type(el).__name__ == "Html")
    assert "[7] Seal temperature excursion" in sidebar_html
    assert "da-badge--red" in sidebar_html  # Critical severity badge


def test_sidebar_prompts_when_no_deviation_selected() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()

    sidebar_html = " ".join(el.proto.body for el in at.sidebar if type(el).__name__ == "Html")
    assert "None selected yet" in sidebar_html
