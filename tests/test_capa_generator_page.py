"""UI and integration tests for pages/4_CAPA_Generator.py using Streamlit AppTest."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

from services import ai_service
from services import database

PAGE_PATH = str(
    Path(__file__).resolve().parent.parent / "pages" / "4_CAPA_Generator.py"
)
DEV = "DEV-SAMPLE-001"
_DB_READERS = ("get_all_deviations", "get_deviations", "list_deviations")
_DB_CAPA_ATTRS = ("save_capa_result", "get_rca_result", "get_rca_by_deviation")


@pytest.fixture(autouse=True)
def _force_sample_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide shared-database hooks so sample-mode tests stay deterministic."""
    for attr in (*_DB_READERS, *_DB_CAPA_ATTRS):
        monkeypatch.delattr(database, attr, raising=False)


def _ok_capa_response(data: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "success": True,
        "status": "ok",
        "data": data,
        "error": None,
        "warnings": extra.get("warnings", []),
        "insufficient_info": extra.get("insufficient_info", False),
        "missing_info_notes": extra.get("missing_info_notes", []),
        "meta": {
            "task": "capa_suggestions",
            "is_ai_suggestion": True,
            "requires_human_review": True,
            "human_verified": False,
            "disclaimer": ai_service.STANDARD_DISCLAIMER,
            "model": "gemini-2.5-flash",
        },
    }


def _err_capa_response(error_msg: str) -> dict[str, Any]:
    return {
        "success": False,
        "status": "error",
        "data": None,
        "error": error_msg,
        "warnings": [],
        "insufficient_info": False,
        "missing_info_notes": [],
        "meta": {
            "task": "capa_suggestions",
            "is_ai_suggestion": True,
            "requires_human_review": True,
            "human_verified": False,
            "disclaimer": ai_service.STANDARD_DISCLAIMER,
            "model": "gemini-2.5-flash",
        },
    }


def _run() -> AppTest:
    return AppTest.from_file(PAGE_PATH, default_timeout=15).run()


def _button(at: AppTest, key: str):
    return next(b for b in at.button if b.key == key)


def test_page_renders_sample_deviations_and_disclaimer() -> None:
    at = _run()

    assert not at.exception
    assert at.title[0].value == "CAPA Generator"
    assert any("Preliminary Decision-Support Only" in w.value for w in at.warning)
    assert any("services/database.py" in i.value for i in at.info)
    assert at.session_state["selected_deviation_id"] == DEV
    assert (
        at.session_state["selected_deviation_record"]["title"]
        == "Tablet coating pan inlet temperature excursion"
    )
    assert at.text_area(key=f"capa_ca_action_{DEV}_1") is not None
    assert at.text_area(key=f"capa_pa_action_{DEV}_2") is not None
    assert _button(at, f"capa_copy_ai_{DEV}").disabled


def test_selecting_second_deviation_updates_session_state() -> None:
    at = _run()

    at.selectbox(key="capa_deviation_selector").select("DEV-SAMPLE-002").run()

    assert not at.exception
    assert at.session_state["selected_deviation_id"] == "DEV-SAMPLE-002"
    assert (
        "Missing secondary verification signature"
        in at.session_state["selected_deviation_record"]["title"]
    )


def test_passes_reviewed_investigation_and_saved_rca_to_ai_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def fake_generate_capa(
        deviation: dict[str, Any],
        investigation_findings: dict[str, Any] | None = None,
        rca_findings: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        captured["deviation"] = deviation
        captured["investigation_findings"] = investigation_findings
        captured["rca_findings"] = rca_findings
        return _ok_capa_response(
            {
                "corrective_actions": [
                    {
                        "action": "Calibrate Tablet Coater #2 inlet temperature sensor.",
                        "target": "Sensor accuracy",
                    }
                ],
                "preventive_actions": [
                    {
                        "action": "Add monthly alarm audibility and calibration verification check.",
                        "target": "Preventive maintenance & alarm escalation",
                    }
                ],
            }
        )

    monkeypatch.setattr(ai_service, "generate_capa_suggestions", fake_generate_capa)

    at = AppTest.from_file(PAGE_PATH, default_timeout=15)
    at.session_state["ai_investigation_results"] = {
        DEV: {
            "reviewed_findings": {
                "summary": "Reviewed summary: 68C excursion for 20 minutes.",
                "contributing_factors": "- Possible sensor calibration drift",
                "investigation_questions": "",
                "investigator_notes": "Calibration due next week.",
                "reviewed_by_user": True,
                "reviewed_at": "2026-12-01T00:00:00+00:00",
            }
        }
    }
    at.session_state["rca_results"] = {
        DEV: {
            "saved": {
                "deviation_id": DEV,
                "method": "5 Whys",
                "problem_statement": "Inlet air temperature rose from 60C to 68C.",
                "whys": [
                    {
                        "step": 1,
                        "question": "Why did temperature exceed 60C?",
                        "answer": "PID controller drifted after maintenance.",
                        "evidence": "BMS log",
                    }
                ],
                "proposed_root_cause": "Unverified PID tuning after maintenance.",
                "notes": "Pending QA review.",
                "status": "Preliminary — Pending QA Review",
                "is_confirmed": False,
                "reviewed_by_user": True,
                "saved_at": "2026-12-01T01:00:00+00:00",
            }
        }
    }
    at.run()

    _button(at, f"capa_generate_btn_{DEV}").click().run()

    assert not at.exception
    assert captured["deviation"]["id"] == DEV
    assert (
        captured["investigation_findings"]["summary"]
        == "Reviewed summary: 68C excursion for 20 minutes."
    )
    assert (
        captured["rca_findings"]["proposed_root_cause"]
        == "Unverified PID tuning after maintenance."
    )
    assert any(
        "Calibrate Tablet Coater #2 inlet temperature sensor." in m.value
        for m in at.markdown
    )
    assert any(
        "Add monthly alarm audibility and calibration verification check." in m.value
        for m in at.markdown
    )


def test_copy_edit_add_delete_and_save_preserves_raw_vs_reviewed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw_ca = "Raw AI corrective: Inspect Coater #2 heater relay."
    raw_pa = "Raw AI preventive: Update preventive maintenance checklist."
    monkeypatch.setattr(
        ai_service,
        "generate_capa_suggestions",
        lambda dev, investigation_findings=None, rca_findings=None: _ok_capa_response(
            {
                "corrective_actions": [
                    {"action": raw_ca, "target": "Heater relay"}
                ],
                "preventive_actions": [
                    {"action": raw_pa, "target": "PM checklist"}
                ],
            }
        ),
    )

    at = _run()
    _button(at, f"capa_generate_btn_{DEV}").click().run()
    assert not _button(at, f"capa_copy_ai_{DEV}").disabled

    # Copy raw AI suggestions into editable draft (allocates IDs 3 and 4)
    _button(at, f"capa_copy_ai_{DEV}").click().run()
    assert not at.exception
    assert at.text_area(key=f"capa_ca_action_{DEV}_3").value == raw_ca
    assert at.text_area(key=f"capa_pa_action_{DEV}_4").value == raw_pa

    # Edit copied corrective action
    edited_ca = "QA-reviewed corrective: Replace faulty heater relay and verify 60C setpoint."
    at.text_area(key=f"capa_ca_action_{DEV}_3").set_value(edited_ca).run()

    # Add a second preventive action (allocates ID 5), then remove the copied one (ID 4)
    _button(at, f"capa_pa_add_{DEV}").click().run()
    added_pa = "QA-reviewed preventive: Train operators on secondary alarm escalation SOP."
    at.text_area(key=f"capa_pa_action_{DEV}_5").set_value(added_pa).run()
    at.text_input(key=f"capa_pa_target_{DEV}_5").set_value("Operator training").run()
    _button(at, f"capa_pa_del_{DEV}_4").click().run()

    at.text_area(key=f"capa_notes_{DEV}").set_value(
        "Requires QA Manager and Engineering review."
    ).run()

    # Save without confirmation checkbox should fail with warning
    _button(at, f"capa_save_{DEV}").click().run()
    assert at.session_state["capa_results"][DEV]["saved"] is None
    assert any("confirmation box" in w.value.lower() for w in at.warning)

    # Confirm and save
    at.checkbox(key=f"capa_confirm_{DEV}").check().run()
    _button(at, f"capa_save_{DEV}").click().run()

    assert not at.exception
    entry = at.session_state["capa_results"][DEV]
    saved = entry["saved"]
    assert saved is not None
    assert saved["status"] == "Preliminary — Pending QA Review"
    assert saved["is_approved"] is False
    assert saved["reviewed_by_user"] is True
    assert saved["corrective_actions"] == [
        {"step": 1, "action": edited_ca, "target": "Heater relay"}
    ]
    assert saved["preventive_actions"] == [
        {"step": 1, "action": added_pa, "target": "Operator training"}
    ]
    assert saved["review_notes"] == "Requires QA Manager and Engineering review."

    # Raw AI suggestion remains untouched and distinct from user-reviewed draft
    assert (
        entry["ai_suggestions"]["data"]["corrective_actions"][0]["action"] == raw_ca
    )
    assert entry["ai_suggestions"]["meta"]["human_verified"] is False
    assert any("Preliminary CAPA recommendations saved" in s.value for s in at.success)
    assert at.subheader[-1].value == "Saved Preliminary CAPA"


def test_save_validation_blocks_empty_actions_and_orphan_target() -> None:
    at = _run()
    at.checkbox(key=f"capa_confirm_{DEV}").check().run()

    # Completely empty actions
    _button(at, f"capa_save_{DEV}").click().run()
    assert at.session_state["capa_results"][DEV]["saved"] is None
    assert any("at least one corrective or preventive action" in w.value.lower() for w in at.warning)

    # Target filled without action description
    at.text_input(key=f"capa_ca_target_{DEV}_1").set_value("Sensor drift").run()
    _button(at, f"capa_save_{DEV}").click().run()
    assert at.session_state["capa_results"][DEV]["saved"] is None
    assert any("target without an action description" in w.value.lower() for w in at.warning)


def test_api_error_and_insufficient_info_handled_gracefully(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        ai_service,
        "generate_capa_suggestions",
        lambda *a, **k: _err_capa_response("Gemini API key is not configured."),
    )
    at = _run()
    _button(at, f"capa_generate_btn_{DEV}").click().run()

    assert not at.exception
    assert any("Gemini API key is not configured." in e.value for e in at.error)

    monkeypatch.setattr(
        ai_service,
        "generate_capa_suggestions",
        lambda *a, **k: _ok_capa_response(
            {
                "corrective_actions": [
                    {"action": "Quarantine affected batch.", "target": "Batch disposition"}
                ],
                "preventive_actions": [],
            },
            insufficient_info=True,
            missing_info_notes=["Root cause verification details are missing."],
            warnings=["No RCA findings provided."],
        ),
    )
    _button(at, f"capa_generate_btn_{DEV}").click().run()

    assert not at.exception
    assert any(
        "Root cause verification details are missing." in w.value for w in at.warning
    )
    assert any("No RCA findings provided." in w.value for w in at.warning)


def test_draft_survives_switching_deviations() -> None:
    at = _run()
    at.text_area(key=f"capa_ca_action_{DEV}_1").set_value("Check sensor wiring.").run()

    at.selectbox(key="capa_deviation_selector").select("DEV-SAMPLE-002").run()
    assert at.text_area(key="capa_ca_action_DEV-SAMPLE-002_1").value == ""

    at.selectbox(key="capa_deviation_selector").select(DEV).run()
    assert not at.exception
    assert at.text_area(key=f"capa_ca_action_{DEV}_1").value == "Check sensor wiring."


def test_database_mode_loads_and_persists_when_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_records = [
        {
            "id": 1,
            "title": "Granulation endpoint exceeded",
            "description": "Wet granulation ran past validated endpoint time.",
            "deviation_date": "2026-12-01",
            "category": "Process",
            "severity": "Major",
            "status": "Pending CAPA",
            "area_or_equipment": "Granulator #1",
            "product_or_batch": "Paracetamol 500mg / Batch B-300",
            "immediate_action": "Batch placed on QA hold.",
        },
        {
            "id": 2,
            "title": "Label count mismatch",
            "description": "Reconciliation found 12 missing labels.",
            "category": "Packaging",
            "severity": "Minor",
            "status": "Open",
        },
    ]
    persisted: list[dict[str, Any]] = []
    monkeypatch.setattr(
        database, "get_all_deviations", lambda *a, **k: db_records, raising=False
    )
    monkeypatch.setattr(
        database, "save_capa_result", lambda rec: persisted.append(rec), raising=False
    )

    at = _run()

    assert not at.exception
    assert not any("sample deviations" in i.value for i in at.info)
    assert at.session_state["selected_deviation_id"] == "1"

    at.text_area(key="capa_ca_action_1_1").set_value("Reconcile batch granulation log.").run()
    at.checkbox(key="capa_confirm_1").check().run()
    _button(at, "capa_save_1").click().run()

    assert not at.exception
    assert len(persisted) == 1
    assert persisted[0]["deviation_id"] == "1"
    assert persisted[0]["status"] == "Preliminary — Pending QA Review"
    assert persisted[0]["is_approved"] is False
    assert any("shared database" in s.value for s in at.success)


def test_empty_database_shows_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        database, "get_all_deviations", lambda *a, **k: [], raising=False
    )

    at = _run()

    assert not at.exception
    assert any("No deviation records available" in w.value for w in at.warning)
