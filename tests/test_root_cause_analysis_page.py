"""UI tests for pages/3_Root_Cause_Analysis.py using Streamlit AppTest."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

from services import ai_service

PAGE_PATH = str(
    Path(__file__).resolve().parent.parent / "pages" / "3_Root_Cause_Analysis.py"
)
DEV = "DEV-SAMPLE-001"


def _response(success: bool, data: dict | None = None, error: str | None = None) -> dict:
    return {
        "success": success,
        "status": "ok" if success else "error",
        "data": data,
        "error": error,
        "warnings": [],
        "insufficient_info": False,
        "missing_info_notes": [],
        "meta": {
            "task": "followup_questions",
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


def test_page_renders_with_disclaimer_and_five_whys() -> None:
    at = _run()

    assert not at.exception
    assert at.title[0].value == "Root Cause Analysis — 5 Whys"
    assert any("Preliminary Decision-Support Only" in w.value for w in at.warning)
    for step in range(1, 6):
        assert at.text_area(key=f"rca_answer_{DEV}_{step}") is not None
    assert "Tablet coating pan" in at.text_input(key=f"rca_question_{DEV}_1").value
    assert at.text_area(key=f"rca_problem_{DEV}").value.startswith("Tablet coating pan")


def test_ai_followup_button_disabled_until_answered() -> None:
    at = _run()
    assert _button(at, f"rca_ai_btn_{DEV}_1").disabled

    at.text_area(key=f"rca_answer_{DEV}_1").input("Inlet air heater overshot setpoint.").run()
    assert not _button(at, f"rca_ai_btn_{DEV}_1").disabled


def test_ai_followup_uses_shared_service_and_can_fill_next_why(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, Any]] = []

    def fake_followups(deviation, context, history=None, purpose="investigation", max_questions=3):
        calls.append(
            {"deviation": deviation, "context": context, "history": history, "purpose": purpose}
        )
        return _response(
            True,
            {
                "followup_questions": [
                    {"question": "Why was the heater controller not alarming earlier?", "purpose": "Control"},
                    {"question": "Why was the alarm not noticed?", "purpose": "Human factors"},
                ]
            },
        )

    monkeypatch.setattr(ai_service, "generate_followup_questions", fake_followups)

    at = _run()
    at.text_area(key=f"rca_answer_{DEV}_1").input("Inlet air heater overshot setpoint.").run()
    _button(at, f"rca_ai_btn_{DEV}_1").click().run()

    assert not at.exception
    assert len(calls) == 1
    assert calls[0]["purpose"] == "five_whys"
    assert calls[0]["context"]["current_why_answer"] == "Inlet air heater overshot setpoint."
    assert calls[0]["deviation"]["id"] == DEV
    assert any("Why was the alarm not noticed?" in m.value for m in at.markdown)

    _button(at, f"rca_use_q_{DEV}_1_1").click().run()
    assert not at.exception
    assert at.text_input(key=f"rca_question_{DEV}_2").value == "Why was the alarm not noticed?"

    # Second step's follow-up receives Why 1 as history.
    at.text_area(key=f"rca_answer_{DEV}_2").input("Operator was on another line.").run()
    _button(at, f"rca_ai_btn_{DEV}_2").click().run()
    assert calls[1]["history"][0]["answer"] == "Inlet air heater overshot setpoint."


def test_ai_error_is_shown_without_crashing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        ai_service,
        "generate_followup_questions",
        lambda *a, **k: _response(False, error="AI service request timed out."),
    )
    at = _run()
    at.text_area(key=f"rca_answer_{DEV}_1").input("Heater overshoot.").run()
    _button(at, f"rca_ai_btn_{DEV}_1").click().run()

    assert not at.exception
    assert any("timed out" in e.value for e in at.error)


def test_save_requires_confirmation_and_an_answer() -> None:
    at = _run()
    _button(at, f"rca_save_{DEV}").click().run()
    assert any("confirmation box" in w.value for w in at.warning)

    at.checkbox(key=f"rca_confirm_{DEV}").check().run()
    _button(at, f"rca_save_{DEV}").click().run()
    assert any("Answer at least Why 1" in w.value for w in at.warning)
    assert at.session_state["rca_results"][DEV]["saved"] is None


def test_save_stores_preliminary_unconfirmed_record() -> None:
    at = _run()
    at.text_area(key=f"rca_answer_{DEV}_1").input("Heater overshot the setpoint.").run()
    at.text_input(key=f"rca_evidence_{DEV}_1").input("BMS trend log").run()
    at.text_area(key=f"rca_answer_{DEV}_2").input("Controller PID tuning changed.").run()
    _button(at, f"rca_copy_last_{DEV}").click().run()
    assert at.text_area(key=f"rca_root_cause_{DEV}").value == "Controller PID tuning changed."

    at.checkbox(key=f"rca_confirm_{DEV}").check().run()
    _button(at, f"rca_save_{DEV}").click().run()

    assert not at.exception
    saved = at.session_state["rca_results"][DEV]["saved"]
    assert saved["status"] == "Preliminary — Pending QA Review"
    assert saved["is_confirmed"] is False
    assert saved["method"] == "5 Whys"
    assert [w["step"] for w in saved["whys"]] == [1, 2]
    assert saved["whys"][0]["evidence"] == "BMS trend log"
    assert saved["proposed_root_cause"] == "Controller PID tuning changed."
    assert any("Preliminary RCA saved" in s.value for s in at.success)
    assert at.subheader[-1].value == "Saved Preliminary RCA"


def test_gap_in_chain_is_flagged() -> None:
    at = _run()
    at.text_area(key=f"rca_answer_{DEV}_1").input("Heater overshoot.").run()
    at.text_area(key=f"rca_answer_{DEV}_3").input("Skipped step two.").run()
    assert any("Why step(s) 2" in w.value for w in at.warning)


def test_draft_survives_switching_deviations() -> None:
    at = _run()
    at.text_area(key=f"rca_answer_{DEV}_1").input("Draft answer.").run()

    at.selectbox(key="rca_deviation_selector").select("DEV-SAMPLE-002").run()
    assert at.text_area(key="rca_answer_DEV-SAMPLE-002_1").value == ""

    at.selectbox(key="rca_deviation_selector").select(DEV).run()
    assert not at.exception
    assert at.text_area(key=f"rca_answer_{DEV}_1").value == "Draft answer."


def test_uses_reviewed_investigation_findings_as_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    def fake_followups(deviation, context, history=None, purpose="investigation", max_questions=3):
        captured.update(context)
        return _response(True, {"followup_questions": [{"question": "Q?", "purpose": ""}]})

    monkeypatch.setattr(ai_service, "generate_followup_questions", fake_followups)

    at = AppTest.from_file(PAGE_PATH, default_timeout=15)
    at.session_state["ai_investigation_results"] = {
        DEV: {
            "reviewed_findings": {
                "summary": "Reviewed summary.",
                "contributing_factors": "- Sensor drift",
                "investigation_questions": "",
                "investigator_notes": "",
                "reviewed_by_user": True,
                "reviewed_at": "2026-12-01T00:00:00+00:00",
            }
        }
    }
    at.run()
    at.text_area(key=f"rca_answer_{DEV}_1").input("Heater overshoot.").run()
    _button(at, f"rca_ai_btn_{DEV}_1").click().run()

    assert captured["reviewed_contributing_factors"] == "- Sensor drift"
