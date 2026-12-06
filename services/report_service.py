"""Report Management persistence and assembly service for DeviationAssist AI.

Manages preliminary investigation reports stored in SQLite (`reports` table)
and assembles structured report payloads from deviation records and upstream
AI Investigation, 5 Whys RCA, and CAPA data (with safe fallback support when
other modules are not yet populated).

All reports default to status "Draft - Preliminary" and track per-section
provenance (`source`: "ai_suggestion" vs "user_input") and review state
(`user_reviewed`: bool). Reports never claim confirmed root causes, approved
CAPAs, or GMP compliance, and never alter or write to the `deviations` table.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from services import database as shared_database

DEFAULT_REPORT_STATUS = "Draft - Preliminary"
VALID_SOURCES = ("ai_suggestion", "user_input")
FORBIDDEN_STATUS_TERMS = ("approved", "confirmed", "gmp")

REPORT_SECTIONS: tuple[tuple[str, str, str], ...] = (
    ("deviation_details", "Deviation Details", "user_input"),
    ("incident_summary", "Incident Summary", "ai_suggestion"),
    ("potential_contributing_factors", "Potential Contributing Factors", "ai_suggestion"),
    ("five_whys_analysis", "5 Whys Root Cause Analysis", "user_input"),
    ("corrective_actions", "Corrective Actions", "ai_suggestion"),
    ("preventive_actions", "Preventive Actions", "ai_suggestion"),
)

SECTION_LABELS: dict[str, str] = {key: label for key, label, _ in REPORT_SECTIONS}

# Fallback sample deviations used only when services/database.py does not yet
# expose get_all_deviations() / get_deviation().
SAMPLE_DEVIATIONS: list[dict[str, Any]] = [
    {
        "id": "DEV-SAMPLE-001",
        "title": "Tablet coating pan inlet temperature excursion",
        "description": (
            "During film coating of Paracetamol 500mg Batch B-204, inlet air "
            "temperature rose from the 60°C setpoint to 68°C for approximately "
            "20 minutes before the operator noticed the alarm."
        ),
        "deviation_date": "2026-11-15",
        "category": "Equipment",
        "severity": "Major",
        "status": "Under Investigation",
        "area_or_equipment": "Tablet Coater #2",
        "product_or_batch": "Paracetamol 500mg / Batch B-204",
        "immediate_action": "Coating paused and batch placed on QA hold.",
        "created_at": "2026-11-15T08:30:00+00:00",
        "updated_at": "2026-11-15T09:00:00+00:00",
    },
    {
        "id": "DEV-SAMPLE-002",
        "title": "Missing secondary verification signature on compounding log",
        "description": (
            "During routine batch record review for Ibuprofen Oral Suspension "
            "Batch S-118, the line clearance verification step lacked the second "
            "operator signature prior to dispensing."
        ),
        "deviation_date": "2026-11-18",
        "category": "Documentation",
        "severity": "Minor",
        "status": "Open",
        "area_or_equipment": "Liquid Compounding Suite A",
        "product_or_batch": "Ibuprofen Suspension / Batch S-118",
        "immediate_action": "Batch record quarantined pending QA review.",
        "created_at": "2026-11-18T10:15:00+00:00",
        "updated_at": "2026-11-18T10:15:00+00:00",
    },
]

_MOCK_FALLBACK_INVESTIGATIONS: dict[str, dict[str, Any]] = {
    "DEV-SAMPLE-001": {
        "incident_summary": (
            "Preliminary summary (mock fallback): Inlet air temperature in Tablet Coater #2 "
            "exceeded the 60°C setpoint, reaching 68°C for approximately 20 minutes during "
            "Paracetamol 500mg Batch B-204 film coating before the alarm was observed. "
            "Coating was paused and the batch was placed on QA hold."
        ),
        "potential_contributing_factors": [
            {
                "category": "Equipment",
                "factor": "Potential heater control loop or temperature sensor drift requiring calibration check.",
                "basis_in_input": "Inlet air temperature rose from 60°C setpoint to 68°C.",
            },
            {
                "category": "Human / Alarm Response",
                "factor": "Possible delayed alarm audibility or operator coverage gap at Tablet Coater #2.",
                "basis_in_input": "Excursion lasted approximately 20 minutes before operator noticed the alarm.",
            },
        ],
        "five_whys_analysis": {
            "method": "5 Whys",
            "problem_statement": "Tablet Coater #2 inlet air temperature rose to 68°C (setpoint 60°C) for ~20 minutes.",
            "whys": [
                {
                    "step": 1,
                    "question": "Why did the inlet air temperature rise to 68°C?",
                    "answer": "Preliminary hypothesis: heating control output remained elevated above setpoint.",
                    "evidence": "Pending BMS trend and maintenance log verification.",
                },
                {
                    "step": 2,
                    "question": "Why was the excursion not corrected before 20 minutes?",
                    "answer": "Preliminary hypothesis: alarm notification was not immediately observed at the workstation.",
                    "evidence": "Pending operator shift log review.",
                },
            ],
            "proposed_root_cause": (
                "Preliminary hypothesis only (not confirmed): heater control/sensor drift combined "
                "with delayed alarm acknowledgement."
            ),
            "notes": "Requires QA verification against calibration records and BMS alarm history.",
            "status": "Preliminary — Pending QA Review",
        },
        "corrective_actions": [
            {
                "action": "Suggested action: Inspect and verify calibration of Tablet Coater #2 inlet temperature sensor and controller.",
                "target": "Equipment control accuracy prior to resuming coating.",
            },
            {
                "action": "Suggested action: Perform QA evaluation of quarantined Paracetamol 500mg Batch B-204.",
                "target": "Product impact assessment (unapproved recommendation).",
            },
        ],
        "preventive_actions": [
            {
                "action": "Suggested action: Review high-temperature alarm thresholds and escalation alerts for coater stations.",
                "target": "Earlier detection of future thermal excursions.",
            },
        ],
    },
    "DEV-SAMPLE-002": {
        "incident_summary": (
            "Preliminary summary (mock fallback): During batch record review for Ibuprofen Oral "
            "Suspension Batch S-118, the line clearance verification step in Liquid Compounding "
            "Suite A was missing the required second operator signature prior to dispensing. "
            "The batch record was quarantined pending QA review."
        ),
        "potential_contributing_factors": [
            {
                "category": "Process / Documentation",
                "factor": "Potential handoff gap or unclear check-point prompt prior to dispensing sign-off.",
                "basis_in_input": "Line clearance lacked the second operator signature before dispensing.",
            },
        ],
        "five_whys_analysis": {
            "method": "5 Whys",
            "problem_statement": "Line clearance verification lacked second operator signature prior to dispensing Batch S-118.",
            "whys": [
                {
                    "step": 1,
                    "question": "Why was the second operator signature missing on the line clearance step?",
                    "answer": "Preliminary hypothesis: dispensing proceeded before secondary verification was documented.",
                    "evidence": "Batch record review finding; operator interview pending.",
                },
            ],
            "proposed_root_cause": (
                "Preliminary hypothesis only (not confirmed): pre-dispensing verification sign-off "
                "checkpoint was bypassed or overlooked during compounding setup."
            ),
            "notes": "Pending QA interviews with compounding and verification operators.",
            "status": "Preliminary — Pending QA Review",
        },
        "corrective_actions": [
            {
                "action": "Suggested action: Complete QA batch record investigation and verify line clearance status for Batch S-118.",
                "target": "Documented reconciliation before batch disposition.",
            },
        ],
        "preventive_actions": [
            {
                "action": "Suggested action: Reinforce dual-signature hold-point verification prior to dispensing.",
                "target": "Prevent recurrence of incomplete line clearance documentation.",
            },
        ],
    },
}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resolve_db_path(db_path: Path | str | None = None) -> Path | str:
    """Resolve the SQLite database path dynamically at call time.

    Reads `database.DEFAULT_DB_PATH` dynamically inside the function rather than
    caching it at import time so pytest temporary database overrides work cleanly.
    """
    if db_path is not None:
        return db_path
    dynamic_default = getattr(shared_database, "DEFAULT_DB_PATH", None)
    return dynamic_default if dynamic_default else "data/deviationassist.db"


def _connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    resolved = _resolve_db_path(db_path)
    path_str = str(resolved)
    if path_str != ":memory:":
        Path(path_str).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path_str)
    conn.row_factory = sqlite3.Row
    return conn


def _try_int(value: Any) -> int | None:
    """Convert an integer or numeric string to int, returning None otherwise."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    text = str(value or "").strip()
    if text and (text.isdigit() or (text.startswith("-") and text[1:].isdigit())):
        return int(text)
    return None


def _normalize_deviation_id(deviation_id: Any) -> int | str:
    """Normalize numeric deviation IDs to int while preserving sample string IDs."""
    if isinstance(deviation_id, bool):
        raise ValueError("deviation_id must be an integer or non-empty string.")
    int_val = _try_int(deviation_id)
    if int_val is not None:
        return int_val
    cleaned = str(deviation_id or "").strip()
    if not cleaned:
        raise ValueError("deviation_id is required to save a report.")
    return cleaned


def _validate_status(status: Any) -> str:
    """Validate report status, defaulting to 'Draft - Preliminary'."""
    cleaned = str(status or "").strip()
    if not cleaned:
        return DEFAULT_REPORT_STATUS
    lowered = cleaned.lower()
    for term in FORBIDDEN_STATUS_TERMS:
        if term in lowered:
            raise ValueError(
                f"Invalid report status '{cleaned}'. Reports are preliminary decision-support "
                "records and must never claim approval, confirmed status, or GMP compliance."
            )
    return cleaned


def is_section_empty(content: Any) -> bool:
    """Return True if a section's content is empty or contains only blank values."""
    if content is None:
        return True
    if isinstance(content, str):
        return not content.strip()
    if isinstance(content, (list, tuple, set)):
        return len(content) == 0 or all(is_section_empty(item) for item in content)
    if isinstance(content, dict):
        return len(content) == 0 or all(is_section_empty(v) for v in content.values())
    return False


def format_section_status_label(section: dict[str, Any] | None) -> str:
    """Return a clear provenance and human-review label for a report section."""
    if not isinstance(section, dict):
        return "[AI Suggestion - Pending User Review]"
    source = str(section.get("source") or "ai_suggestion").strip()
    user_reviewed = bool(section.get("user_reviewed", False))

    if user_reviewed:
        if source == "ai_suggestion":
            return "[User Reviewed - AI-Assisted]"
        return "[User Reviewed]"
    if source == "user_input":
        return "[User Input - Pending User Review]"
    return "[AI Suggestion - Pending User Review]"


def _normalize_sections(raw_sections: Any) -> dict[str, dict[str, Any]]:
    """Normalize report sections to include canonical keys and provenance metadata."""
    source_dict = raw_sections if isinstance(raw_sections, dict) else {}
    normalized: dict[str, dict[str, Any]] = {}

    for key, label, default_source in REPORT_SECTIONS:
        entry = source_dict.get(key)
        if isinstance(entry, dict) and (
            "content" in entry or "source" in entry or "user_reviewed" in entry
        ):
            content = entry.get("content", "")
            raw_source = str(entry.get("source") or default_source).strip()
            if raw_source not in VALID_SOURCES:
                raise ValueError(
                    f"Invalid section source '{raw_source}' for '{key}'. "
                    f"Expected one of {VALID_SOURCES}."
                )
            user_reviewed = bool(entry.get("user_reviewed", False))
            title = str(entry.get("title") or label).strip() or label
        else:
            content = entry if entry is not None else ""
            raw_source = default_source
            user_reviewed = False
            title = label

        normalized[key] = {
            "title": title,
            "content": content,
            "source": raw_source,
            "user_reviewed": user_reviewed,
        }

    return normalized


def _extract_sections_from_report_data(report_data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Extract and normalize sections from `sections`, `content_json`, or top-level keys."""
    if isinstance(report_data.get("sections"), dict):
        return _normalize_sections(report_data["sections"])

    raw_content = report_data.get("content_json")
    if isinstance(raw_content, str) and raw_content.strip():
        parsed = json.loads(raw_content)
        if isinstance(parsed, dict):
            raw_sections = parsed.get("sections") if "sections" in parsed else parsed
            return _normalize_sections(raw_sections)
    elif isinstance(raw_content, dict):
        raw_sections = raw_content.get("sections") if "sections" in raw_content else raw_content
        return _normalize_sections(raw_sections)

    top_level = {key: report_data[key] for key, _, _ in REPORT_SECTIONS if key in report_data}
    return _normalize_sections(top_level)


def _row_to_report(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a SQLite row from `reports` into a structured Python dictionary."""
    content_json_str = str(row["content_json"])
    try:
        parsed_content = json.loads(content_json_str)
    except json.JSONDecodeError:
        parsed_content = {}

    raw_sections = (
        parsed_content.get("sections")
        if isinstance(parsed_content, dict) and "sections" in parsed_content
        else parsed_content
    )
    sections = _normalize_sections(raw_sections)

    raw_dev_id = row["deviation_id"]
    int_dev_id = _try_int(raw_dev_id)
    dev_id: int | str = int_dev_id if int_dev_id is not None else str(raw_dev_id)

    return {
        "id": int(row["id"]),
        "deviation_id": dev_id,
        "title": str(row["title"]),
        "content_json": content_json_str,
        "sections": sections,
        "status": str(row["status"]),
        "created_at": str(row["created_at"]),
        "updated_at": str(row["updated_at"]),
    }


def init_reports_table(db_path: Path | str | None = None) -> Path:
    """Create the `reports` SQLite table if it does not already exist."""
    resolved = _resolve_db_path(db_path)
    with _connect(resolved) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                deviation_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                content_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Draft - Preliminary',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    return Path(str(resolved))


def save_report(
    report_data: dict[str, Any],
    db_path: Path | str | None = None,
) -> dict[str, Any]:
    """Insert or update an investigation report in SQLite and return the saved record.

    Links to deviations via `deviation_id` (stored as integer when numeric) without
    ever altering or writing to the `deviations` table.
    """
    if not isinstance(report_data, dict):
        raise ValueError("report_data must be a dictionary.")

    deviation_id = _normalize_deviation_id(report_data.get("deviation_id"))
    title = str(report_data.get("title") or "").strip()
    if not title:
        title = f"Preliminary Investigation Report - Deviation {deviation_id}"

    status = _validate_status(report_data.get("status"))
    sections = _extract_sections_from_report_data(report_data)
    content_payload = {
        "schema_version": 1,
        "sections": sections,
    }
    content_json = json.dumps(content_payload, ensure_ascii=False)

    resolved = _resolve_db_path(db_path)
    init_reports_table(resolved)
    now_iso = _utc_now_iso()
    report_id = report_data.get("id")

    with _connect(resolved) as conn:
        if report_id is not None:
            existing = conn.execute(
                "SELECT id FROM reports WHERE id = ?",
                (int(report_id),),
            ).fetchone()
            if existing is not None:
                conn.execute(
                    """
                    UPDATE reports
                    SET deviation_id = ?, title = ?, content_json = ?, status = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (deviation_id, title, content_json, status, now_iso, int(report_id)),
                )
                conn.commit()
                saved_id = int(report_id)
            else:
                created_at = str(report_data.get("created_at") or "").strip() or now_iso
                cursor = conn.execute(
                    """
                    INSERT INTO reports (id, deviation_id, title, content_json, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (int(report_id), deviation_id, title, content_json, status, created_at, now_iso),
                )
                conn.commit()
                saved_id = int(cursor.lastrowid)
        else:
            created_at = str(report_data.get("created_at") or "").strip() or now_iso
            cursor = conn.execute(
                """
                INSERT INTO reports (deviation_id, title, content_json, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (deviation_id, title, content_json, status, created_at, now_iso),
            )
            conn.commit()
            saved_id = int(cursor.lastrowid)

        row = conn.execute(
            "SELECT id, deviation_id, title, content_json, status, created_at, updated_at "
            "FROM reports WHERE id = ?",
            (saved_id,),
        ).fetchone()

    if row is None:  # pragma: no cover - defensive guard
        raise RuntimeError("Failed to retrieve report immediately after saving.")
    return _row_to_report(row)


def list_reports(
    deviation_id: str | int | None = None,
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Return saved reports ordered from newest to oldest, optionally filtered by deviation_id."""
    resolved = _resolve_db_path(db_path)
    init_reports_table(resolved)
    with _connect(resolved) as conn:
        if deviation_id is not None and str(deviation_id).strip():
            normalized_id = _normalize_deviation_id(deviation_id)
            rows = conn.execute(
                """
                SELECT id, deviation_id, title, content_json, status, created_at, updated_at
                FROM reports
                WHERE deviation_id = ?
                ORDER BY created_at DESC, id DESC
                """,
                (normalized_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, deviation_id, title, content_json, status, created_at, updated_at
                FROM reports
                ORDER BY created_at DESC, id DESC
                """
            ).fetchall()
    return [_row_to_report(row) for row in rows]


def get_report(
    report_id: int,
    db_path: Path | str | None = None,
) -> dict[str, Any] | None:
    """Retrieve a single saved report by primary key ID, or None if not found."""
    resolved = _resolve_db_path(db_path)
    init_reports_table(resolved)
    with _connect(resolved) as conn:
        row = conn.execute(
            """
            SELECT id, deviation_id, title, content_json, status, created_at, updated_at
            FROM reports
            WHERE id = ?
            """,
            (int(report_id),),
        ).fetchone()
    return _row_to_report(row) if row is not None else None


def load_deviations() -> tuple[list[dict[str, Any]], str]:
    """Load deviations via `database.get_all_deviations()` when available, else fallback."""
    reader = getattr(shared_database, "get_all_deviations", None)
    if callable(reader):
        records = reader()
        if isinstance(records, list):
            return [r for r in records if isinstance(r, dict)], "database"
    return [dict(item) for item in SAMPLE_DEVIATIONS], "sample"


def _lookup_deviation(deviation_id: str | int) -> dict[str, Any] | None:
    """Resolve a deviation via `database.get_deviation()`, `database.get_all_deviations()`, or samples."""
    dev_id_str = str(deviation_id).strip()
    int_id = _try_int(deviation_id)

    single_reader = getattr(shared_database, "get_deviation", None)
    if callable(single_reader) and int_id is not None:
        try:
            record = single_reader(int_id)
            if isinstance(record, dict) and record:
                return record
        except Exception:
            pass

    all_reader = getattr(shared_database, "get_all_deviations", None)
    if callable(all_reader):
        try:
            records = all_reader()
            if isinstance(records, list):
                for rec in records:
                    if isinstance(rec, dict) and str(rec.get("id") or "").strip() == dev_id_str:
                        return rec
        except Exception:
            pass

    for sample in SAMPLE_DEVIATIONS:
        if str(sample.get("id") or "").strip() == dev_id_str:
            return dict(sample)
    return None


def _lookup_rca_from_db(deviation_id: str | int) -> dict[str, Any] | None:
    """Read saved 5 Whys RCA from `database.get_rca_result()` if implemented."""
    reader = getattr(shared_database, "get_rca_result", None)
    if not callable(reader):
        return None
    int_id = _try_int(deviation_id)
    arg: int | str = int_id if int_id is not None else str(deviation_id).strip()
    try:
        result = reader(arg)
        if isinstance(result, dict) and result:
            return result
    except Exception:
        pass
    return None


def _read_session_state_entry(store_key: str, dev_id_str: str) -> dict[str, Any] | None:
    """Safely read `<store_key>[str(deviation_id)]` from Streamlit session_state if active."""
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner import get_script_run_ctx
    except ImportError:
        return None

    if get_script_run_ctx() is not None:
        session_state: Any = st.session_state
    else:
        overridden = vars(st).get("session_state")
        if not isinstance(overridden, dict):
            return None
        session_state = overridden

    try:
        store = session_state.get(store_key)
    except Exception:
        return None

    if isinstance(store, dict):
        entry = store.get(dev_id_str)
        if isinstance(entry, dict):
            return entry
    return None


def _extract_investigation_sections(
    investigation_entry: dict[str, Any] | None,
    fallback: dict[str, Any],
    *,
    use_mock_fallback: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build incident_summary and potential_contributing_factors from Marun's session state.

    Prefers user-reviewed/edited findings from `reviewed_findings` when present
    and falls back per-section to raw `ai_suggestions` (tracking `source` as
    `"user_input"` vs `"ai_suggestion"` and `user_reviewed` accurately).
    """
    summary_section: dict[str, Any] | None = None
    factors_section: dict[str, Any] | None = None

    if isinstance(investigation_entry, dict):
        reviewed = investigation_entry.get("reviewed_findings") or {}
        suggestions = investigation_entry.get("ai_suggestions") or {}
        is_reviewed = bool(reviewed.get("reviewed_by_user", False))

        reviewed_summary = str(reviewed.get("summary") or "").strip()
        reviewed_notes = str(reviewed.get("investigator_notes") or "").strip()
        reviewed_factors = str(reviewed.get("contributing_factors") or "").strip()

        raw_summary = suggestions.get("summary") or {}
        raw_factors = suggestions.get("contributing_factors") or {}
        summary_data = (
            raw_summary.get("data")
            if isinstance(raw_summary, dict) and raw_summary.get("success")
            else None
        )
        factors_data = (
            raw_factors.get("data")
            if isinstance(raw_factors, dict) and raw_factors.get("success")
            else None
        )

        if reviewed_summary or reviewed_notes:
            summary_content = reviewed_summary
            if reviewed_notes:
                summary_content = (
                    f"{summary_content}\n\nInvestigator Notes:\n{reviewed_notes}"
                    if summary_content
                    else f"Investigator Notes:\n{reviewed_notes}"
                )
            summary_section = {
                "title": SECTION_LABELS["incident_summary"],
                "content": summary_content,
                "source": "user_input",
                "user_reviewed": is_reviewed,
            }
        elif isinstance(summary_data, dict):
            summary_text = str(summary_data.get("summary") or "").strip()
            facts = summary_data.get("key_facts_observed") or []
            if facts:
                fact_lines = "\n".join(f"- {f}" for f in facts if str(f).strip())
                if fact_lines:
                    summary_text = f"{summary_text}\n\nKey Facts Observed:\n{fact_lines}".strip()
            if summary_text:
                summary_section = {
                    "title": SECTION_LABELS["incident_summary"],
                    "content": summary_text,
                    "source": "ai_suggestion",
                    "user_reviewed": False,
                }

        if reviewed_factors:
            factors_section = {
                "title": SECTION_LABELS["potential_contributing_factors"],
                "content": reviewed_factors,
                "source": "user_input",
                "user_reviewed": is_reviewed,
            }
        elif isinstance(factors_data, dict):
            factors_list = factors_data.get("potential_contributing_factors") or []
            if factors_list:
                factors_section = {
                    "title": SECTION_LABELS["potential_contributing_factors"],
                    "content": factors_list,
                    "source": "ai_suggestion",
                    "user_reviewed": False,
                }

    if summary_section is None:
        summary_section = {
            "title": SECTION_LABELS["incident_summary"],
            "content": fallback.get("incident_summary", "") if (use_mock_fallback and fallback) else "",
            "source": "ai_suggestion",
            "user_reviewed": False,
        }

    if factors_section is None:
        factors_section = {
            "title": SECTION_LABELS["potential_contributing_factors"],
            "content": (
                fallback.get("potential_contributing_factors", [])
                if (use_mock_fallback and fallback)
                else []
            ),
            "source": "ai_suggestion",
            "user_reviewed": False,
        }

    return summary_section, factors_section


def _format_saved_rca_content(saved_rca: dict[str, Any]) -> dict[str, Any]:
    """Extract Afra's canonical saved 5 Whys structure without dropping metadata."""
    raw_whys = saved_rca.get("whys") or []
    cleaned_whys = [
        {
            "step": int(w.get("step", idx)),
            "question": str(w.get("question") or "").strip(),
            "answer": str(w.get("answer") or "").strip(),
            "evidence": str(w.get("evidence") or "").strip(),
        }
        for idx, w in enumerate(raw_whys, start=1)
        if isinstance(w, dict)
    ]
    return {
        "method": str(saved_rca.get("method") or "5 Whys").strip(),
        "problem_statement": str(saved_rca.get("problem_statement") or "").strip(),
        "whys": cleaned_whys,
        "proposed_root_cause": str(saved_rca.get("proposed_root_cause") or "").strip(),
        "notes": str(saved_rca.get("notes") or "").strip(),
        "status": str(saved_rca.get("status") or "Preliminary — Pending QA Review").strip(),
        "reviewed_by_user": bool(saved_rca.get("reviewed_by_user", False)),
        "saved_at": str(saved_rca.get("saved_at") or "").strip(),
        "used_investigation_findings": bool(saved_rca.get("used_investigation_findings", False)),
    }


def _extract_rca_section(
    deviation_id: str | int,
    rca_entry: dict[str, Any] | None,
    fallback: dict[str, Any],
    *,
    use_mock_fallback: bool,
) -> dict[str, Any]:
    """Build five_whys_analysis section from saved RCA, database.get_rca_result, or fallback."""
    saved_rca: dict[str, Any] | None = None
    if isinstance(rca_entry, dict):
        candidate = rca_entry.get("saved")
        if isinstance(candidate, dict):
            saved_rca = candidate
        elif "whys" in rca_entry and "problem_statement" in rca_entry and "draft" not in rca_entry:
            saved_rca = rca_entry

    if saved_rca is None:
        db_rca = _lookup_rca_from_db(deviation_id)
        if isinstance(db_rca, dict):
            candidate = db_rca.get("saved") if "saved" in db_rca else db_rca
            if isinstance(candidate, dict):
                saved_rca = candidate

    if isinstance(saved_rca, dict) and (
        saved_rca.get("whys")
        or str(saved_rca.get("proposed_root_cause") or "").strip()
        or str(saved_rca.get("problem_statement") or "").strip()
    ):
        return {
            "title": SECTION_LABELS["five_whys_analysis"],
            "content": _format_saved_rca_content(saved_rca),
            "source": "user_input",
            "user_reviewed": bool(saved_rca.get("reviewed_by_user", False)),
        }

    if isinstance(rca_entry, dict):
        draft = rca_entry.get("draft")
        if isinstance(draft, dict):
            answered = [
                {
                    "step": idx,
                    "question": str(w.get("question") or "").strip(),
                    "answer": str(w.get("answer") or "").strip(),
                    "evidence": str(w.get("evidence") or "").strip(),
                }
                for idx, w in enumerate(draft.get("whys") or [], start=1)
                if isinstance(w, dict) and str(w.get("answer") or "").strip()
            ]
            if answered or str(draft.get("proposed_root_cause") or "").strip():
                return {
                    "title": SECTION_LABELS["five_whys_analysis"],
                    "content": {
                        "method": "5 Whys",
                        "problem_statement": str(draft.get("problem_statement") or "").strip(),
                        "whys": answered,
                        "proposed_root_cause": str(draft.get("proposed_root_cause") or "").strip(),
                        "notes": str(draft.get("notes") or "").strip(),
                        "status": "Draft - Preliminary",
                        "reviewed_by_user": False,
                        "saved_at": "",
                        "used_investigation_findings": False,
                    },
                    "source": "user_input",
                    "user_reviewed": False,
                }

    if use_mock_fallback and fallback.get("five_whys_analysis"):
        return {
            "title": SECTION_LABELS["five_whys_analysis"],
            "content": fallback["five_whys_analysis"],
            "source": "ai_suggestion",
            "user_reviewed": False,
        }

    return {
        "title": SECTION_LABELS["five_whys_analysis"],
        "content": "",
        "source": "user_input",
        "user_reviewed": False,
    }


def _extract_capa_sections(
    capa_entry: dict[str, Any] | None,
    fallback: dict[str, Any],
    *,
    use_mock_fallback: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build corrective_actions and preventive_actions sections."""
    if isinstance(capa_entry, dict):
        reviewed = capa_entry.get("reviewed_capa") or capa_entry.get("saved") or {}
        if isinstance(reviewed, dict) and (
            reviewed.get("corrective_actions") or reviewed.get("preventive_actions")
        ):
            is_reviewed = bool(reviewed.get("reviewed_by_user", False))
            source = "user_input" if is_reviewed else "ai_suggestion"
            return (
                {
                    "title": SECTION_LABELS["corrective_actions"],
                    "content": reviewed.get("corrective_actions", []),
                    "source": source,
                    "user_reviewed": is_reviewed,
                },
                {
                    "title": SECTION_LABELS["preventive_actions"],
                    "content": reviewed.get("preventive_actions", []),
                    "source": source,
                    "user_reviewed": is_reviewed,
                },
            )

        ai_capa = capa_entry.get("ai_suggestions") or {}
        data = ai_capa.get("data") if isinstance(ai_capa, dict) and ai_capa.get("success") else ai_capa
        if isinstance(data, dict) and (
            data.get("corrective_actions") or data.get("preventive_actions")
        ):
            return (
                {
                    "title": SECTION_LABELS["corrective_actions"],
                    "content": data.get("corrective_actions", []),
                    "source": "ai_suggestion",
                    "user_reviewed": False,
                },
                {
                    "title": SECTION_LABELS["preventive_actions"],
                    "content": data.get("preventive_actions", []),
                    "source": "ai_suggestion",
                    "user_reviewed": False,
                },
            )

    if use_mock_fallback and fallback:
        return (
            {
                "title": SECTION_LABELS["corrective_actions"],
                "content": fallback.get("corrective_actions", []),
                "source": "ai_suggestion",
                "user_reviewed": False,
            },
            {
                "title": SECTION_LABELS["preventive_actions"],
                "content": fallback.get("preventive_actions", []),
                "source": "ai_suggestion",
                "user_reviewed": False,
            },
        )

    return (
        {
            "title": SECTION_LABELS["corrective_actions"],
            "content": [],
            "source": "ai_suggestion",
            "user_reviewed": False,
        },
        {
            "title": SECTION_LABELS["preventive_actions"],
            "content": [],
            "source": "ai_suggestion",
            "user_reviewed": False,
        },
    )


def build_report_from_deviation(
    deviation_id: str | int,
    *,
    deviation: dict[str, Any] | None = None,
    investigation_entry: dict[str, Any] | None = None,
    rca_entry: dict[str, Any] | None = None,
    capa_entry: dict[str, Any] | None = None,
    use_mock_fallback: bool = False,
) -> dict[str, Any]:
    """Assemble a preliminary investigation report dictionary for a deviation ID.

    Reads deviations from `database.get_deviation()` / `database.get_all_deviations()`
    when available, extracts AI Investigation, 5 Whys RCA (`st.session_state["rca_results"]`
    or `database.get_rca_result()`), and CAPA data, and leaves missing sections empty
    (displayed as "Not yet available") unless `use_mock_fallback=True` is requested.
    """
    normalized_dev_id = _normalize_deviation_id(deviation_id)
    dev_id_str = str(normalized_dev_id)

    resolved_deviation = dict(deviation) if isinstance(deviation, dict) else _lookup_deviation(normalized_dev_id)
    if resolved_deviation is None:
        resolved_deviation = {
            "id": normalized_dev_id,
            "title": f"Deviation Record {dev_id_str}",
            "description": "",
            "deviation_date": "",
            "category": "",
            "severity": "",
            "status": "",
            "area_or_equipment": "",
            "product_or_batch": "",
            "immediate_action": "",
            "created_at": "",
            "updated_at": "",
        }

    if investigation_entry is None:
        investigation_entry = _read_session_state_entry("ai_investigation_results", dev_id_str)
    if rca_entry is None:
        rca_entry = _read_session_state_entry("rca_results", dev_id_str)
    if capa_entry is None:
        capa_entry = _read_session_state_entry("capa_results", dev_id_str)

    dev_title = str(resolved_deviation.get("title") or f"Deviation {dev_id_str}").strip()
    fallback = _MOCK_FALLBACK_INVESTIGATIONS.get(dev_id_str, {})

    summary_sec, factors_sec = _extract_investigation_sections(
        investigation_entry, fallback, use_mock_fallback=use_mock_fallback
    )
    rca_sec = _extract_rca_section(
        normalized_dev_id, rca_entry, fallback, use_mock_fallback=use_mock_fallback
    )
    corrective_sec, preventive_sec = _extract_capa_sections(
        capa_entry, fallback, use_mock_fallback=use_mock_fallback
    )

    raw_rec_id = resolved_deviation.get("id")
    details_id = raw_rec_id if raw_rec_id not in (None, "") else normalized_dev_id
    details_content = {
        "id": details_id,
        "title": dev_title,
        "description": str(resolved_deviation.get("description") or "").strip(),
        "deviation_date": str(
            resolved_deviation.get("deviation_date") or resolved_deviation.get("date") or ""
        ).strip(),
        "category": str(resolved_deviation.get("category") or "").strip(),
        "severity": str(resolved_deviation.get("severity") or "").strip(),
        "status": str(resolved_deviation.get("status") or "").strip(),
        "area_or_equipment": str(
            resolved_deviation.get("area_or_equipment")
            or resolved_deviation.get("equipment")
            or resolved_deviation.get("department")
            or ""
        ).strip(),
        "product_or_batch": str(resolved_deviation.get("product_or_batch") or "").strip(),
        "immediate_action": str(
            resolved_deviation.get("immediate_action")
            or resolved_deviation.get("immediate_action_taken")
            or ""
        ).strip(),
        "created_at": str(resolved_deviation.get("created_at") or "").strip(),
        "updated_at": str(resolved_deviation.get("updated_at") or "").strip(),
    }

    now_iso = _utc_now_iso()
    sections = _normalize_sections(
        {
            "deviation_details": {
                "title": SECTION_LABELS["deviation_details"],
                "content": details_content,
                "source": "user_input",
                "user_reviewed": False,
            },
            "incident_summary": summary_sec,
            "potential_contributing_factors": factors_sec,
            "five_whys_analysis": rca_sec,
            "corrective_actions": corrective_sec,
            "preventive_actions": preventive_sec,
        }
    )

    return {
        "deviation_id": normalized_dev_id,
        "title": f"Preliminary Investigation Report - {dev_title}",
        "status": DEFAULT_REPORT_STATUS,
        "created_at": now_iso,
        "updated_at": now_iso,
        "sections": sections,
    }
