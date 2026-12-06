"""UI and integration tests for pages/1_Deviation_Management.py using AppTest."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from services import database

PAGE_PATH = str(
    Path(__file__).resolve().parent.parent / "pages" / "1_Deviation_Management.py"
)


@pytest.fixture(autouse=True)
def isolated_db(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Redirect database.DEFAULT_DB_PATH to a temporary file for each test."""
    db_file = tmp_path / "deviation_mgmt_test.db"
    monkeypatch.setattr(database, "DEFAULT_DB_PATH", db_file)
    return db_file


def _run_page() -> AppTest:
    """Start the Deviation Management page in AppTest."""
    return AppTest.from_file(PAGE_PATH, default_timeout=15).run()


def _button_by_label(at: AppTest, label: str):
    """Find a rendered button or form submit button by its visible label."""
    return next(b for b in at.button if b.label == label)


def test_page_renders_seeded_deviations_and_tabs(isolated_db: Path) -> None:
    at = _run_page()

    assert not at.exception
    assert isolated_db.exists()
    assert at.title[0].value == "Deviation Management"
    assert [tab.label for tab in at.tabs] == [
        "Deviation Records",
        "Create Deviation",
        "Edit Deviation",
    ]
    assert len(at.dataframe) == 1

    df = at.dataframe[0].value
    assert len(df) == len(database.SAMPLE_DEVIATIONS)
    assert list(df.columns) == [
        "ID",
        "Title",
        "Date",
        "Category",
        "Severity",
        "Status",
        "Area / Equipment",
        "Product / Batch",
    ]


def test_create_deviation_persists_and_selects_in_session_state(
    isolated_db: Path,
) -> None:
    at = _run_page()
    initial_count = len(database.get_all_deviations(db_path=isolated_db))

    at.text_input(key="create_title").input("pH meter calibration drift during buffer prep")
    at.date_input(key="create_date").set_value(date(2026, 12, 4))
    at.selectbox(key="create_category").select("Quality Control")
    at.selectbox(key="create_severity").select("Major")
    at.selectbox(key="create_status").select("Open")
    at.text_input(key="create_area").input("QC Lab Bench #3")
    at.text_input(key="create_batch").input("Phosphate Buffer / Lot PB-12")
    at.text_area(key="create_description").input(
        "pH meter failed daily two-point verification by +0.18 pH units prior to batch testing."
    )
    at.text_area(key="create_immediate_action").input(
        "Instrument tagged out of service and samples re-tested on backup meter."
    )
    at = _button_by_label(at, "Create Deviation").click().run()

    assert not at.exception
    assert any("created and selected" in s.value.lower() for s in at.success)

    records = database.get_all_deviations(db_path=isolated_db)
    assert len(records) == initial_count + 1
    created = next(
        r for r in records if r["title"] == "pH meter calibration drift during buffer prep"
    )
    assert created["deviation_date"] == "2026-12-04"
    assert created["category"] == "Quality Control"
    assert created["severity"] == "Major"
    assert created["status"] == "Open"
    assert created["area_or_equipment"] == "QC Lab Bench #3"
    assert created["product_or_batch"] == "Phosphate Buffer / Lot PB-12"

    assert isinstance(at.session_state["selected_deviation_id"], str)
    assert at.session_state["selected_deviation_id"] == str(created["id"])
    assert at.session_state["selected_deviation_record"]["id"] == created["id"]
    assert at.session_state["selected_deviation_record"]["title"] == created["title"]

    df = at.dataframe[0].value
    assert len(df) == initial_count + 1
    assert "pH meter calibration drift during buffer prep" in df["Title"].tolist()
    assert at.text_input(key="create_title").value == ""


@pytest.mark.parametrize(
    ("title_value", "description_value", "expected_error"),
    [
        (
            "   ",
            "Detailed incident description exceeding the fifteen-character minimum.",
            "title is required",
        ),
        (
            "Valid deviation title",
            "Too short",
            "at least 15 characters",
        ),
    ],
)
def test_create_validation_errors_show_st_error_and_save_nothing(
    isolated_db: Path,
    title_value: str,
    description_value: str,
    expected_error: str,
) -> None:
    at = _run_page()
    initial_count = len(database.get_all_deviations(db_path=isolated_db))

    at.text_input(key="create_title").input(title_value)
    at.text_area(key="create_description").input(description_value)
    at = _button_by_label(at, "Create Deviation").click().run()

    assert not at.exception
    assert any(expected_error in err.value.lower() for err in at.error)
    assert len(database.get_all_deviations(db_path=isolated_db)) == initial_count


def test_status_filter_and_search_narrow_records() -> None:
    at = _run_page()

    at = at.selectbox(key="dev_mgmt_status_filter").select("Closed").run()
    assert not at.exception
    closed_df = at.dataframe[0].value
    assert len(closed_df) == 1
    assert closed_df["Status"].tolist() == ["Closed"]

    at = at.selectbox(key="dev_mgmt_status_filter").select("All").run()
    at = at.text_input(key="dev_mgmt_search").input("Paracetamol").run()
    assert not at.exception
    search_df = at.dataframe[0].value
    assert len(search_df) == 1
    assert "Tablet coating pan" in search_df["Title"].iloc[0]

    at = at.text_input(key="dev_mgmt_search").input("nonexistent-xyz-999").run()
    assert not at.exception
    assert len(at.dataframe) == 0
    assert any("no deviation records match" in info.value.lower() for info in at.info)


def test_select_for_investigation_workflow_sets_session_state(
    isolated_db: Path,
) -> None:
    at = _run_page()
    records = database.get_all_deviations(db_path=isolated_db)
    target = next(r for r in records if r["status"] == "Open")
    target_id = str(target["id"])

    at = at.selectbox(key="dev_mgmt_record_selector").select(target_id).run()
    assert not at.exception

    at = at.button(key="dev_mgmt_select_for_workflow_btn").click().run()
    assert not at.exception

    assert isinstance(at.session_state["selected_deviation_id"], str)
    assert at.session_state["selected_deviation_id"] == target_id
    assert at.session_state["selected_deviation_record"]["id"] == target["id"]
    assert at.session_state["selected_deviation_record"]["title"] == target["title"]
    assert any("selected for the investigation workflow" in s.value.lower() for s in at.success)
    assert at.selectbox(key="dev_mgmt_edit_selector").value == target_id


def test_edit_deviation_updates_record_and_selected_session_state(
    isolated_db: Path,
) -> None:
    at = _run_page()
    records = database.get_all_deviations(db_path=isolated_db)
    target = next(r for r in records if r["status"] == "Open")
    target_id = str(target["id"])

    # Select target deviation first so edit updates also refresh selected_deviation_record.
    at = at.selectbox(key="dev_mgmt_record_selector").select(target_id).run()
    at = at.button(key="dev_mgmt_select_for_workflow_btn").click().run()
    assert at.selectbox(key="dev_mgmt_edit_selector").value == target_id

    updated_title = "Missing secondary verification signature (QA reviewed)"
    at.text_input(key=f"edit_{target_id}_title").input(updated_title)
    at.selectbox(key=f"edit_{target_id}_status").select("Under Investigation")
    at.selectbox(key=f"edit_{target_id}_severity").select("Major")
    at.text_area(key=f"edit_{target_id}_immediate_action").input(
        "Compounding log quarantined and supervisor notified."
    )
    at = _button_by_label(at, "Save Changes").click().run()

    assert not at.exception
    assert any("updated deviation" in s.value.lower() for s in at.success)

    refreshed = database.get_deviation(target["id"], db_path=isolated_db)
    assert refreshed is not None
    assert refreshed["title"] == updated_title
    assert refreshed["status"] == "Under Investigation"
    assert refreshed["severity"] == "Major"
    assert (
        refreshed["immediate_action"]
        == "Compounding log quarantined and supervisor notified."
    )

    assert at.session_state["selected_deviation_id"] == target_id
    assert at.session_state["selected_deviation_record"]["title"] == updated_title
    assert at.session_state["selected_deviation_record"]["status"] == "Under Investigation"
    assert at.session_state["selected_deviation_record"]["severity"] == "Major"
