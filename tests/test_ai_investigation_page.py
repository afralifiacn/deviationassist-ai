"""UI and integration tests for pages/2_AI_Investigation.py using Streamlit AppTest."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from services import ai_service, database

PAGE_PATH = str(
    Path(__file__).resolve().parent.parent / "pages" / "2_AI_Investigation.py"
)
_DB_READERS = ("get_all_deviations", "get_deviations", "list_deviations")


@pytest.fixture(autouse=True)
def _force_sample_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide shared-database readers so sample-mode tests stay deterministic.

    Prevents tests that verify built-in sample deviations (DEV-SAMPLE-*) from
    reading a local SQLite file or switching behavior when services/database.py
    provides get_all_deviations(). Database-mode tests explicitly patch
    database.get_all_deviations back in.
    """
    for reader_name in _DB_READERS:
        monkeypatch.delattr(database, reader_name, raising=False)


def _ok_response(task: str, data: dict, **extra: object) -> dict:
    return {
        "success": True,
        "status": "ok",
        "data": data,
        "error": None,
        "warnings": extra.get("warnings", []),
        "insufficient_info": extra.get("insufficient_info", False),
        "missing_info_notes": extra.get("missing_info_notes", []),
        "meta": {
            "task": task,
            "is_ai_suggestion": True,
            "requires_human_review": True,
            "human_verified": False,
            "disclaimer": ai_service.STANDARD_DISCLAIMER,
            "model": "gemini-2.5-flash",
        },
    }


def _err_response(task: str, error_msg: str) -> dict:
    return {
        "success": False,
        "status": "error",
        "data": None,
        "error": error_msg,
        "warnings": [],
        "insufficient_info": False,
        "missing_info_notes": [],
        "meta": {
            "task": task,
            "is_ai_suggestion": True,
            "requires_human_review": True,
            "human_verified": False,
            "disclaimer": ai_service.STANDARD_DISCLAIMER,
            "model": "gemini-2.5-flash",
        },
    }


def test_page_renders_sample_deviations_and_disclaimer() -> None:
    at = AppTest.from_file(PAGE_PATH, default_timeout=15).run()

    assert not at.exception
    assert at.title[0].value == "AI-Assisted Deviation Investigation"
    assert any("Preliminary Decision-Support Only" in w.value for w in at.warning)
    assert any("services/database.py" in i.value for i in at.info)
    assert at.session_state["selected_deviation_id"] == "DEV-SAMPLE-001"
    assert (
        at.session_state["selected_deviation_record"]["title"]
        == "Tablet coating pan inlet temperature excursion"
    )


def test_selecting_second_deviation_updates_session_state() -> None:
    at = AppTest.from_file(PAGE_PATH, default_timeout=15).run()

    selector = at.selectbox(key="ai_inv_deviation_selector")
    selector.select("DEV-SAMPLE-002").run()

    assert not at.exception
    assert at.session_state["selected_deviation_id"] == "DEV-SAMPLE-002"
    assert (
        "Missing secondary verification signature"
        in at.session_state["selected_deviation_record"]["title"]
    )
    assert (
        "second operator signature"
        in at.session_state["selected_deviation_record"]["description"]
    )


def test_generate_ai_outputs_and_preserve_raw_vs_reviewed_separation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw_summary = "Raw AI summary: inlet air temperature reached 68C for 20 minutes."
    monkeypatch.setattr(
        ai_service,
        "generate_incident_summary",
        lambda dev: _ok_response(
            "incident_summary",
            {
                "summary": raw_summary,
                "key_facts_observed": ["Setpoint 60C exceeded to 68C."],
            },
        ),
    )
    monkeypatch.setattr(
        ai_service,
        "generate_contributing_factors",
        lambda dev, additional_context=None: _ok_response(
            "contributing_factors",
            {
                "potential_contributing_factors": [
                    {
                        "category": "Equipment",
                        "factor": "Possible temperature sensor calibration drift.",
                        "basis_in_input": "Temp rose from 60C to 68C.",
                    }
                ]
            },
        ),
    )
    monkeypatch.setattr(
        ai_service,
        "generate_investigation_questions",
        lambda dev, contributing_factors=None, focus_area=None: _ok_response(
            "investigation_questions",
            {
                "investigation_questions": [
                    {
                        "question": "When was the inlet sensor last calibrated?",
                        "rationale": "Checks whether drift caused the excursion.",
                    }
                ]
            },
        ),
    )
    monkeypatch.setattr(
        ai_service,
        "generate_followup_questions",
        lambda dev, context, history=None, purpose="investigation", max_questions=3: _ok_response(
            "followup_questions",
            {
                "followup_questions": [
                    {
                        "question": "Were alarm thresholds logged in the SCADA audit trail?",
                        "purpose": "Verify alarm detection timing.",
                    }
                ]
            },
        ),
    )

    at = AppTest.from_file(PAGE_PATH, default_timeout=15).run()
    dev_key = "DEV-SAMPLE-001"

    at.button(key=f"btn_summary_{dev_key}").click().run()
    at.button(key=f"btn_factors_{dev_key}").click().run()
    at.button(key=f"btn_questions_{dev_key}").click().run()

    at.text_area(key=f"followup_context_{dev_key}").set_value(
        "Operator heard alarm after returning from break."
    ).run()
    at.button(key=f"btn_followup_{dev_key}").click().run()

    assert not at.exception
    entry = at.session_state["ai_investigation_results"][dev_key]
    assert entry["ai_suggestions"]["summary"]["data"]["summary"] == raw_summary
    assert entry["ai_suggestions"]["contributing_factors"]["success"] is True
    assert entry["ai_suggestions"]["investigation_questions"]["success"] is True
    assert entry["ai_suggestions"]["followup_questions"]["success"] is True

    # Copy AI suggestions into review draft and verify human confirmation is required
    at.button(key=f"copy_ai_draft_{dev_key}").click().run()
    edited_text = "QA-reviewed summary: Confirmed 68C excursion on Coater #2; sensor check scheduled."
    at.text_area(key=f"review_summary_{dev_key}").set_value(edited_text).run()

    # Attempt to save without confirming checkbox
    at.button(key=f"save_review_{dev_key}").click().run()
    assert entry["reviewed_findings"]["reviewed_by_user"] is False
    assert any("check the human-review confirmation box" in w.value.lower() for w in at.warning)

    # Confirm and save
    at.checkbox(key=f"review_confirm_{dev_key}").check().run()
    at.button(key=f"save_review_{dev_key}").click().run()

    assert not at.exception
    saved_entry = at.session_state["ai_investigation_results"][dev_key]
    assert saved_entry["reviewed_findings"]["reviewed_by_user"] is True
    assert saved_entry["reviewed_findings"]["summary"] == edited_text
    assert saved_entry["reviewed_findings"]["reviewed_at"] is not None
    # Raw AI suggestion remains untouched and distinct from user-edited text
    assert saved_entry["ai_suggestions"]["summary"]["data"]["summary"] == raw_summary
    assert saved_entry["ai_suggestions"]["summary"]["meta"]["human_verified"] is False


def test_api_error_and_insufficient_info_displayed_gracefully(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        ai_service,
        "generate_incident_summary",
        lambda dev: _err_response(
            "incident_summary",
            "Gemini API key is not configured.",
        ),
    )
    monkeypatch.setattr(
        ai_service,
        "generate_contributing_factors",
        lambda dev, additional_context=None: _ok_response(
            "contributing_factors",
            {
                "potential_contributing_factors": [
                    {
                        "category": "Process",
                        "factor": "Possible alarm response delay.",
                        "basis_in_input": "20-minute delay noted.",
                    }
                ]
            },
            insufficient_info=True,
            missing_info_notes=["Sensor calibration date is missing."],
        ),
    )

    at = AppTest.from_file(PAGE_PATH, default_timeout=15).run()
    dev_key = "DEV-SAMPLE-001"

    at.button(key=f"btn_summary_{dev_key}").click().run()
    assert not at.exception
    assert any("Gemini API key is not configured." in e.value for e in at.error)

    at.button(key=f"btn_factors_{dev_key}").click().run()
    assert not at.exception
    assert any("Sensor calibration date is missing." in w.value for w in at.warning)


def test_loads_from_shared_database_when_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_records = [
        {
            "id": 1,
            "title": "Database-backed deviation record",
            "description": "Loaded from shared database service during integration.",
            "deviation_date": "2026-12-01",
            "category": "Packaging",
            "severity": "Major",
            "status": "Open",
            "area_or_equipment": "Blister Line #1",
            "product_or_batch": "Amoxicillin 500mg / Batch A-312",
            "immediate_action": "Line paused for QA check.",
            "created_at": "2026-12-01T08:00:00+00:00",
            "updated_at": "2026-12-01T08:00:00+00:00",
        },
        {
            "id": 2,
            "title": "Second numeric database deviation",
            "description": "Secondary database deviation for selector and key testing.",
            "deviation_date": "2026-12-02",
            "category": "Equipment",
            "severity": "Minor",
            "status": "Under Investigation",
            "area_or_equipment": "Tablet Coater #2",
            "product_or_batch": "Paracetamol 500mg / Batch B-204",
            "immediate_action": "Sensor inspection requested.",
            "created_at": "2026-12-02T09:00:00+00:00",
            "updated_at": "2026-12-02T09:00:00+00:00",
        },
    ]
    monkeypatch.setattr(
        database,
        "get_all_deviations",
        lambda *a, **k: db_records,
        raising=False,
    )

    at = AppTest.from_file(PAGE_PATH, default_timeout=15).run()

    assert not at.exception
    assert not any("sample deviations" in i.value for i in at.info)
    assert at.session_state["selected_deviation_id"] == "1"
    assert (
        at.session_state["selected_deviation_record"]["title"]
        == "Database-backed deviation record"
    )
    assert at.button(key="btn_summary_1") is not None

    at.selectbox(key="ai_inv_deviation_selector").select("2").run()
    assert not at.exception
    assert at.session_state["selected_deviation_id"] == "2"
    assert (
        at.session_state["selected_deviation_record"]["title"]
        == "Second numeric database deviation"
    )
    assert at.button(key="btn_summary_2") is not None


def test_empty_database_shows_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(database, "get_all_deviations", lambda *a, **k: [], raising=False)

    at = AppTest.from_file(PAGE_PATH, default_timeout=15).run()

    assert not at.exception
    assert any("No deviation records available" in w.value for w in at.warning)
