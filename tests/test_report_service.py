"""Unit tests for services/report_service.py using temporary SQLite databases."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
import streamlit as st

from services import database, report_service


def test_dynamic_database_default_db_path_resolution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """report_service must resolve database.DEFAULT_DB_PATH dynamically at call time."""
    temp_db = tmp_path / "dynamic_override.db"
    monkeypatch.setattr(database, "DEFAULT_DB_PATH", temp_db, raising=False)

    saved = report_service.save_report(
        {
            "deviation_id": 1,
            "title": "Dynamic Path Report",
            "sections": {},
        }
    )

    assert temp_db.exists()
    assert saved["deviation_id"] == 1
    assert isinstance(saved["deviation_id"], int)
    assert report_service.get_report(saved["id"]) is not None
    assert len(report_service.list_reports(deviation_id="1")) == 1
    assert len(report_service.list_reports(deviation_id=1)) == 1


def test_init_reports_table_creates_expected_schema_without_deviations_table(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "nested" / "test_reports.db"
    returned_path = report_service.init_reports_table(db_path=db_path)

    assert returned_path == db_path
    assert db_path.exists()

    with sqlite3.connect(db_path) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        cols = {
            row[1]: row[2]
            for row in conn.execute("PRAGMA table_info(reports)").fetchall()
        }

    assert "reports" in tables
    assert "deviations" not in tables
    assert set(cols.keys()) == {
        "id",
        "deviation_id",
        "title",
        "content_json",
        "status",
        "created_at",
        "updated_at",
    }
    assert cols["deviation_id"].upper() == "INTEGER"


def test_save_and_get_report_persists_sections_and_metadata(tmp_path: Path) -> None:
    db_path = tmp_path / "reports.db"
    report_input = {
        "deviation_id": 1,
        "title": "Coating Excursion Report",
        "sections": {
            "deviation_details": {
                "content": {"id": 1, "title": "Coating Excursion"},
                "source": "user_input",
                "user_reviewed": True,
            },
            "incident_summary": {
                "content": "Temperature exceeded 60C setpoint for 20 minutes.",
                "source": "ai_suggestion",
                "user_reviewed": False,
            },
            "potential_contributing_factors": {
                "content": [{"category": "Equipment", "factor": "Heater drift"}],
                "source": "ai_suggestion",
                "user_reviewed": True,
            },
            "five_whys_analysis": {
                "content": {
                    "problem_statement": "Inlet temp rose to 68C",
                    "whys": [{"step": 1, "question": "Why?", "answer": "Controller drift"}],
                    "proposed_root_cause": "Preliminary hypothesis: controller drift",
                },
                "source": "user_input",
                "user_reviewed": True,
            },
            "corrective_actions": {
                "content": [{"action": "Verify sensor calibration", "target": "Coater #2"}],
                "source": "ai_suggestion",
                "user_reviewed": False,
            },
            "preventive_actions": {
                "content": "",
                "source": "ai_suggestion",
                "user_reviewed": False,
            },
        },
    }

    saved = report_service.save_report(report_input, db_path=db_path)

    assert isinstance(saved["id"], int)
    assert saved["deviation_id"] == 1
    assert saved["title"] == "Coating Excursion Report"
    assert saved["status"] == "Draft - Preliminary"
    assert saved["created_at"]
    assert saved["updated_at"]

    parsed_json = json.loads(saved["content_json"])
    assert set(parsed_json["sections"].keys()) == {
        "deviation_details",
        "incident_summary",
        "potential_contributing_factors",
        "five_whys_analysis",
        "corrective_actions",
        "preventive_actions",
    }

    fetched = report_service.get_report(saved["id"], db_path=db_path)
    assert fetched is not None
    assert fetched["id"] == saved["id"]
    assert fetched["deviation_id"] == 1
    assert fetched["sections"]["deviation_details"]["source"] == "user_input"
    assert fetched["sections"]["deviation_details"]["user_reviewed"] is True
    assert fetched["sections"]["incident_summary"]["source"] == "ai_suggestion"
    assert fetched["sections"]["incident_summary"]["user_reviewed"] is False
    assert fetched["sections"]["potential_contributing_factors"]["user_reviewed"] is True

    assert report_service.get_report(99999, db_path=db_path) is None


def test_save_report_updates_existing_record(tmp_path: Path) -> None:
    db_path = tmp_path / "update.db"
    initial = report_service.save_report(
        report_service.build_report_from_deviation("DEV-SAMPLE-001", use_mock_fallback=True),
        db_path=db_path,
    )

    updated_payload = dict(initial)
    updated_payload["title"] = "Updated Preliminary Report"
    updated_payload["sections"]["incident_summary"]["user_reviewed"] = True
    updated_payload["sections"]["incident_summary"]["source"] = "user_input"

    updated = report_service.save_report(updated_payload, db_path=db_path)

    assert updated["id"] == initial["id"]
    assert updated["created_at"] == initial["created_at"]
    assert updated["title"] == "Updated Preliminary Report"
    assert updated["sections"]["incident_summary"]["user_reviewed"] is True
    assert updated["sections"]["incident_summary"]["source"] == "user_input"
    assert len(report_service.list_reports(db_path=db_path)) == 1


def test_list_reports_filters_by_integer_and_string_deviation_id(tmp_path: Path) -> None:
    db_path = tmp_path / "list.db"
    report_service.save_report(
        report_service.build_report_from_deviation(1),
        db_path=db_path,
    )
    report_service.save_report(
        report_service.build_report_from_deviation(2),
        db_path=db_path,
    )
    report_service.save_report(
        report_service.build_report_from_deviation("1"),
        db_path=db_path,
    )

    all_reports = report_service.list_reports(db_path=db_path)
    dev1_reports = report_service.list_reports(deviation_id=1, db_path=db_path)
    dev1_str_reports = report_service.list_reports(deviation_id="1", db_path=db_path)
    dev2_reports = report_service.list_reports(deviation_id=2, db_path=db_path)

    assert len(all_reports) == 3
    assert len(dev1_reports) == 2
    assert len(dev1_str_reports) == 2
    assert all(r["deviation_id"] == 1 for r in dev1_reports)
    assert len(dev2_reports) == 1
    assert dev2_reports[0]["deviation_id"] == 2


@pytest.mark.parametrize(
    "bad_status",
    ["Approved", "Confirmed Root Cause", "GMP Compliant", "Final Approved"],
)
def test_save_report_rejects_forbidden_statuses(tmp_path: Path, bad_status: str) -> None:
    db_path = tmp_path / "forbidden.db"
    payload = report_service.build_report_from_deviation("DEV-SAMPLE-001")
    payload["status"] = bad_status

    with pytest.raises(ValueError):
        report_service.save_report(payload, db_path=db_path)


def test_save_report_validates_deviation_id_and_section_source(tmp_path: Path) -> None:
    db_path = tmp_path / "validation.db"

    with pytest.raises(ValueError):
        report_service.save_report({"title": "Missing ID"}, db_path=db_path)

    bad_source = {
        "deviation_id": 1,
        "sections": {
            "incident_summary": {
                "content": "Text",
                "source": "unknown_source",
                "user_reviewed": False,
            }
        },
    }
    with pytest.raises(ValueError):
        report_service.save_report(bad_source, db_path=db_path)


def test_build_report_default_missing_sections_vs_mock_fallback() -> None:
    default_report = report_service.build_report_from_deviation("DEV-SAMPLE-001")
    assert default_report["deviation_id"] == "DEV-SAMPLE-001"
    assert default_report["status"] == "Draft - Preliminary"
    assert default_report["sections"]["deviation_details"]["content"]["title"] == (
        "Tablet coating pan inlet temperature excursion"
    )
    assert report_service.is_section_empty(
        default_report["sections"]["incident_summary"]["content"]
    )
    assert report_service.is_section_empty(
        default_report["sections"]["five_whys_analysis"]["content"]
    )

    mock_report = report_service.build_report_from_deviation(
        "DEV-SAMPLE-001", use_mock_fallback=True
    )
    assert not report_service.is_section_empty(
        mock_report["sections"]["incident_summary"]["content"]
    )
    assert mock_report["sections"]["incident_summary"]["source"] == "ai_suggestion"
    assert mock_report["sections"]["incident_summary"]["user_reviewed"] is False

    unknown_report = report_service.build_report_from_deviation("DEV-UNKNOWN-999")
    assert unknown_report["deviation_id"] == "DEV-UNKNOWN-999"
    assert report_service.is_section_empty(
        unknown_report["sections"]["incident_summary"]["content"]
    )


def test_build_report_loads_natasya_deviation_and_afra_session_state_rca(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sample_db_deviation = {
        "id": 1,
        "title": "Granulation hold time exceeded",
        "description": "Wet granulation batch held 4 hours longer than SOP limit.",
        "deviation_date": "2026-12-01",
        "category": "Process",
        "severity": "Major",
        "status": "Open",
        "area_or_equipment": "Granulator Suite B",
        "product_or_batch": "Metformin 500mg / Batch M-401",
        "immediate_action": "Placed granulation bin on QA hold.",
        "created_at": "2026-12-01T08:00:00+00:00",
        "updated_at": "2026-12-01T09:15:00+00:00",
    }

    monkeypatch.setattr(
        database,
        "get_deviation",
        lambda dev_id: sample_db_deviation if dev_id == 1 else None,
        raising=False,
    )
    monkeypatch.setattr(
        database,
        "get_all_deviations",
        lambda: [sample_db_deviation],
        raising=False,
    )

    fake_session_state = {
        "rca_results": {
            "1": {
                "draft": {},
                "ai_followups": {},
                "saved": {
                    "deviation_id": "1",
                    "method": "5 Whys",
                    "problem_statement": "Granulation batch held past 4h SOP limit.",
                    "whys": [
                        {
                            "step": 1,
                            "question": "Why was the batch held past the SOP limit?",
                            "answer": "Compression suite changeover ran late.",
                            "evidence": "Suite B logbook p. 14",
                        }
                    ],
                    "proposed_root_cause": "Unbuffered changeover scheduling overlap.",
                    "notes": "Pending QA verification of suite log.",
                    "status": "Preliminary — Pending QA Review",
                    "is_confirmed": False,
                    "reviewed_by_user": True,
                    "saved_at": "2026-12-02T10:00:00+00:00",
                    "used_investigation_findings": True,
                },
            }
        },
        "ai_investigation_results": {
            "1": {
                "reviewed_findings": {
                    "summary": "User-verified incident summary.",
                    "contributing_factors": "- Packaging line bottleneck",
                    "investigator_notes": "Confirmed via logbook.",
                    "reviewed_by_user": True,
                },
                "ai_suggestions": {},
            }
        },
        "capa_results": {
            "1": {
                "ai_suggestions": {
                    "success": True,
                    "data": {
                        "corrective_actions": [
                            {"action": "Evaluate held batch", "target": "Batch disposition"}
                        ],
                        "preventive_actions": [
                            {"action": "Add scheduling buffer", "target": "Process flow"}
                        ],
                    },
                }
            }
        },
    }
    monkeypatch.setattr(st, "session_state", fake_session_state)

    devs, mode = report_service.load_deviations()
    assert mode == "database"
    assert devs == [sample_db_deviation]

    report = report_service.build_report_from_deviation(1)

    assert report["deviation_id"] == 1
    details = report["sections"]["deviation_details"]["content"]
    assert details["id"] == 1
    assert details["deviation_date"] == "2026-12-01"
    assert details["area_or_equipment"] == "Granulator Suite B"
    assert details["product_or_batch"] == "Metformin 500mg / Batch M-401"
    assert details["created_at"] == "2026-12-01T08:00:00+00:00"

    rca_sec = report["sections"]["five_whys_analysis"]
    assert rca_sec["source"] == "user_input"
    assert rca_sec["user_reviewed"] is True
    assert rca_sec["content"]["method"] == "5 Whys"
    assert rca_sec["content"]["status"] == "Preliminary — Pending QA Review"
    assert rca_sec["content"]["saved_at"] == "2026-12-02T10:00:00+00:00"
    assert rca_sec["content"]["used_investigation_findings"] is True
    assert rca_sec["content"]["whys"][0]["evidence"] == "Suite B logbook p. 14"

    assert report["sections"]["incident_summary"]["source"] == "user_input"
    assert report["sections"]["incident_summary"]["user_reviewed"] is True
    assert report["sections"]["corrective_actions"]["source"] == "ai_suggestion"
    assert report["sections"]["corrective_actions"]["user_reviewed"] is False


def test_build_report_uses_database_get_rca_result_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        database,
        "get_rca_result",
        lambda dev_id: {
            "method": "5 Whys",
            "problem_statement": "DB RCA problem",
            "whys": [{"step": 1, "question": "Why?", "answer": "DB answer", "evidence": ""}],
            "proposed_root_cause": "Preliminary DB hypothesis",
            "notes": "",
            "status": "Preliminary — Pending QA Review",
            "reviewed_by_user": True,
            "saved_at": "2026-12-03T12:00:00+00:00",
            "used_investigation_findings": False,
        }
        if dev_id == 5
        else None,
        raising=False,
    )

    report = report_service.build_report_from_deviation(5)
    rca_sec = report["sections"]["five_whys_analysis"]
    assert rca_sec["source"] == "user_input"
    assert rca_sec["user_reviewed"] is True
    assert rca_sec["content"]["problem_statement"] == "DB RCA problem"


def test_build_report_reads_marun_raw_and_mixed_reviewed_investigation_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify raw AI suggestions and partial human review from pages/2_AI_Investigation.py."""
    monkeypatch.setattr(
        st,
        "session_state",
        {
            "ai_investigation_results": {
                "DEV-SAMPLE-001": {
                    "ai_suggestions": {
                        "summary": {
                            "success": True,
                            "data": {
                                "summary": "Raw AI summary: inlet temp reached 68C.",
                                "key_facts_observed": ["Setpoint 60C exceeded to 68C."],
                            },
                        },
                        "contributing_factors": {
                            "success": True,
                            "data": {
                                "potential_contributing_factors": [
                                    {
                                        "category": "Equipment",
                                        "factor": "Possible heater PID drift",
                                        "basis_in_input": "Temp rose to 68C",
                                    }
                                ]
                            },
                        },
                        "investigation_questions": None,
                        "followup_questions": None,
                    },
                    "feedback": {},
                    "reviewed_findings": {
                        "summary": "",
                        "contributing_factors": "",
                        "investigation_questions": "",
                        "investigator_notes": "",
                        "reviewed_by_user": False,
                        "reviewed_at": None,
                    },
                },
                "DEV-SAMPLE-002": {
                    "ai_suggestions": {
                        "summary": {
                            "success": True,
                            "data": {
                                "summary": "Raw AI summary for S-118.",
                                "key_facts_observed": [],
                            },
                        },
                        "contributing_factors": {
                            "success": True,
                            "data": {
                                "potential_contributing_factors": [
                                    {
                                        "category": "Documentation",
                                        "factor": "Unverified handoff step",
                                        "basis_in_input": "Missing second signature",
                                    }
                                ]
                            },
                        },
                    },
                    "reviewed_findings": {
                        "summary": "Reviewed summary: second signature missing prior to dispensing.",
                        "contributing_factors": "",
                        "investigation_questions": "",
                        "investigator_notes": "Batch record quarantined.",
                        "reviewed_by_user": True,
                        "reviewed_at": "2026-12-06T08:00:00+00:00",
                    },
                },
            }
        },
    )

    raw_report = report_service.build_report_from_deviation("DEV-SAMPLE-001")
    assert raw_report["sections"]["incident_summary"]["source"] == "ai_suggestion"
    assert raw_report["sections"]["incident_summary"]["user_reviewed"] is False
    assert "Raw AI summary: inlet temp reached 68C." in raw_report["sections"]["incident_summary"]["content"]
    assert "Setpoint 60C exceeded to 68C." in raw_report["sections"]["incident_summary"]["content"]
    assert raw_report["sections"]["potential_contributing_factors"]["source"] == "ai_suggestion"
    assert raw_report["sections"]["potential_contributing_factors"]["user_reviewed"] is False
    assert (
        raw_report["sections"]["potential_contributing_factors"]["content"][0]["factor"]
        == "Possible heater PID drift"
    )

    mixed_report = report_service.build_report_from_deviation("DEV-SAMPLE-002")
    assert mixed_report["sections"]["incident_summary"]["source"] == "user_input"
    assert mixed_report["sections"]["incident_summary"]["user_reviewed"] is True
    assert "Reviewed summary: second signature missing" in mixed_report["sections"]["incident_summary"]["content"]
    assert "Batch record quarantined." in mixed_report["sections"]["incident_summary"]["content"]
    assert mixed_report["sections"]["potential_contributing_factors"]["source"] == "ai_suggestion"
    assert mixed_report["sections"]["potential_contributing_factors"]["user_reviewed"] is False
