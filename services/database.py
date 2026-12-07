"""Shared SQLite database service for DeviationAssist AI.

Provides persistent storage for deviation records in ``data/deviationassist.db``
using Python's built-in ``sqlite3`` module. Designed as the shared persistence
layer imported by Deviation Management and downstream workflow pages.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
import sqlite3
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "deviationassist.db"

MIN_DESCRIPTION_LENGTH = 15

DEVIATION_CATEGORIES: tuple[str, ...] = (
    "Equipment",
    "Process",
    "Documentation",
    "Material",
    "Environment",
    "Packaging",
    "Quality Control",
    "Other",
)

DEVIATION_SEVERITIES: tuple[str, ...] = (
    "Minor",
    "Major",
    "Critical",
)

DEVIATION_STATUSES: tuple[str, ...] = (
    "Open",
    "Under Investigation",
    "Pending CAPA",
    "Closed",
)

DEVIATION_COLUMNS: tuple[str, ...] = (
    "id",
    "title",
    "description",
    "deviation_date",
    "category",
    "severity",
    "status",
    "area_or_equipment",
    "product_or_batch",
    "immediate_action",
    "created_at",
    "updated_at",
)

EDITABLE_FIELDS: tuple[str, ...] = (
    "title",
    "description",
    "deviation_date",
    "category",
    "severity",
    "status",
    "area_or_equipment",
    "product_or_batch",
    "immediate_action",
)

SAMPLE_DEVIATIONS: tuple[dict[str, str], ...] = (
    {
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
    },
    {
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
    },
    {
        "title": "Blister packaging sealing temperature below validated limit",
        "description": (
            "In-process seal integrity check on Amoxicillin 500mg Capsules "
            "Batch A-312 detected two blister strips with incomplete foil "
            "adhesion after sealing jaw temperature dropped to 132°C "
            "(validated range 145-160°C)."
        ),
        "deviation_date": "2026-11-22",
        "category": "Packaging",
        "severity": "Critical",
        "status": "Pending CAPA",
        "area_or_equipment": "Blister Line #1",
        "product_or_batch": "Amoxicillin 500mg / Batch A-312",
        "immediate_action": (
            "Packaging line stopped, affected cartons segregated, and "
            "100% leak test initiated."
        ),
    },
    {
        "title": "Warehouse Zone C relative humidity excursion during HVAC changeover",
        "description": (
            "Continuous monitoring logged 64% RH in Finished Goods Warehouse "
            "Zone C for 35 minutes during scheduled chiller changeover "
            "(alert limit 60% RH); stability evaluation confirmed no impact on "
            "sealed stock."
        ),
        "deviation_date": "2026-11-10",
        "category": "Environment",
        "severity": "Minor",
        "status": "Closed",
        "area_or_equipment": "Warehouse Zone C / HVAC-03",
        "product_or_batch": "Metformin 850mg / Batch M-089",
        "immediate_action": (
            "Backup dehumidifier engaged and QA environmental assessment completed."
        ),
    },
    # Additional samples so dashboard charts show a realistic spread
    # (status: Open 5, Under Investigation 3, Pending CAPA 2, Closed 1;
    #  category: Equipment 4, Process 3, Documentation 2, Packaging 1, Environment 1).
    # Dated before the samples above so those keep their newest-first order.
    {
        "title": "Tablet press compression force drift on station 3",
        "description": (
            "In-process checks on Glibenclamide 5mg Batch G-311 showed compression "
            "force at station 3 drifting 12% below target over 40 minutes, with "
            "tablet hardness trending toward the lower limit."
        ),
        "deviation_date": "2026-11-06",
        "category": "Equipment",
        "severity": "Major",
        "status": "Open",
        "area_or_equipment": "Tablet Press TP-03",
        "product_or_batch": "Glibenclamide 5mg / Batch G-311",
        "immediate_action": "Press stopped; tablets from the affected interval segregated.",
    },
    {
        "title": "Overdue calibration on dissolution bath temperature probe",
        "description": (
            "During dissolution testing of Amlodipine 5mg Batch A-087, the analyst "
            "found the bath temperature probe calibration had expired three days "
            "earlier."
        ),
        "deviation_date": "2026-11-04",
        "category": "Equipment",
        "severity": "Minor",
        "status": "Open",
        "area_or_equipment": "QC Lab / Dissolution Bath DB-1",
        "product_or_batch": "Amlodipine 5mg / Batch A-087",
        "immediate_action": "Testing halted and bath tagged out of service pending calibration.",
    },
    {
        "title": "Autoclave sterilization cycle aborted mid-run",
        "description": (
            "The sterilization cycle for Sterile Water for Injection Batch W-552 "
            "aborted at minute 9 of 15 after a chamber pressure fault alarm; the "
            "load did not complete the validated exposure time."
        ),
        "deviation_date": "2026-10-30",
        "category": "Equipment",
        "severity": "Critical",
        "status": "Under Investigation",
        "area_or_equipment": "Autoclave AC-2",
        "product_or_batch": "Sterile Water for Injection / Batch W-552",
        "immediate_action": "Load quarantined; engineering notified to inspect the pressure sensor.",
    },
    {
        "title": "Granulation exceeded validated mixing time",
        "description": (
            "Wet granulation of Cetirizine 10mg Batch C-140 ran 4 minutes beyond the "
            "validated mixing time because the timer was restarted after a pause."
        ),
        "deviation_date": "2026-11-02",
        "category": "Process",
        "severity": "Major",
        "status": "Open",
        "area_or_equipment": "High-Shear Granulator HSG-1",
        "product_or_batch": "Cetirizine 10mg / Batch C-140",
        "immediate_action": "Granules placed on QA hold pending particle size testing.",
    },
    {
        "title": "Blend hold time exceeded before encapsulation",
        "description": (
            "Final blend of Omeprazole 20mg Batch O-219 was held 30 hours before "
            "encapsulation, exceeding the 24-hour validated hold time due to a "
            "scheduling conflict."
        ),
        "deviation_date": "2026-10-27",
        "category": "Process",
        "severity": "Minor",
        "status": "Open",
        "area_or_equipment": "Encapsulation Room 2",
        "product_or_batch": "Omeprazole 20mg / Batch O-219",
        "immediate_action": "Blend sampled for content uniformity before release to encapsulation.",
    },
    {
        "title": "Fill weight out of limits on oral solution line",
        "description": (
            "Checkweigher data for Dextromethorphan Syrup Batch D-063 showed 18 "
            "bottles below the minimum fill weight during the second hour of filling."
        ),
        "deviation_date": "2026-10-24",
        "category": "Process",
        "severity": "Major",
        "status": "Under Investigation",
        "area_or_equipment": "Liquid Filling Line L-2",
        "product_or_batch": "Dextromethorphan Syrup / Batch D-063",
        "immediate_action": "Underfilled bottles rejected; filling nozzles inspected and cleaned.",
    },
    {
        "title": "Superseded SOP version found at weighing station",
        "description": (
            "During a GMP walkthrough, a superseded revision of the dispensing SOP "
            "was found posted at the weighing booth used for Losartan 50mg Batch L-201."
        ),
        "deviation_date": "2026-10-20",
        "category": "Documentation",
        "severity": "Minor",
        "status": "Pending CAPA",
        "area_or_equipment": "Dispensary Weighing Booth 1",
        "product_or_batch": "Losartan 50mg / Batch L-201",
        "immediate_action": "Superseded copy removed and current revision posted.",
    },
)

_CREATE_DEVIATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS deviations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    deviation_date TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Open',
    area_or_equipment TEXT NOT NULL DEFAULT '',
    product_or_batch TEXT NOT NULL DEFAULT '',
    immediate_action TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

_INSERT_DEVIATION_SQL = """
INSERT INTO deviations (
    title,
    description,
    deviation_date,
    category,
    severity,
    status,
    area_or_equipment,
    product_or_batch,
    immediate_action,
    created_at,
    updated_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
"""

_SELECT_COLUMNS_SQL = ", ".join(DEVIATION_COLUMNS)


def _resolve_db_path(db_path: str | Path | None = None) -> Path:
    """Resolve the SQLite database path, defaulting to data/deviationassist.db."""
    return Path(db_path) if db_path is not None else DEFAULT_DB_PATH


@contextmanager
def _get_connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Open a SQLite connection with transaction handling and guaranteed close."""
    resolved = _resolve_db_path(db_path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(resolved)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def _utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _coerce_id(deviation_id: int | str) -> int | None:
    """Convert a deviation identifier to a positive integer, or None if invalid."""
    if isinstance(deviation_id, bool):
        return None
    if isinstance(deviation_id, int):
        return deviation_id if deviation_id > 0 else None
    text = str(deviation_id or "").strip()
    if not text.isdigit():
        return None
    parsed = int(text)
    return parsed if parsed > 0 else None


def _normalize_date_value(raw_value: Any) -> str:
    """Validate and normalize a date string or date object into YYYY-MM-DD."""
    if isinstance(raw_value, datetime):
        return raw_value.date().isoformat()
    if isinstance(raw_value, date):
        return raw_value.isoformat()
    text = str(raw_value or "").strip()
    if not text:
        raise ValueError("Deviation date is required.")
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as exc:
        raise ValueError("Deviation date must be a valid YYYY-MM-DD date.") from exc


def _validate_and_normalize_payload(
    raw_data: dict[str, Any],
    *,
    default_status: str | None = "Open",
) -> dict[str, str]:
    """Validate and normalize editable deviation fields before saving."""
    if not isinstance(raw_data, dict):
        raise ValueError("Deviation data must be a dictionary.")

    title = str(raw_data.get("title") or "").strip()
    if not title:
        raise ValueError("Deviation title is required.")

    description = str(raw_data.get("description") or "").strip()
    if not description:
        raise ValueError("Deviation description is required.")
    if len(description) < MIN_DESCRIPTION_LENGTH:
        raise ValueError(
            f"Deviation description must be at least {MIN_DESCRIPTION_LENGTH} "
            "characters so downstream AI investigation has sufficient detail."
        )

    deviation_date = _normalize_date_value(raw_data.get("deviation_date"))

    category = str(raw_data.get("category") or "").strip()
    if category not in DEVIATION_CATEGORIES:
        raise ValueError(
            f"Invalid category '{category}'. Allowed values: "
            f"{', '.join(DEVIATION_CATEGORIES)}."
        )

    severity = str(raw_data.get("severity") or "").strip()
    if severity not in DEVIATION_SEVERITIES:
        raise ValueError(
            f"Invalid severity '{severity}'. Allowed values: "
            f"{', '.join(DEVIATION_SEVERITIES)}."
        )

    raw_status = raw_data.get("status")
    status = str(raw_status if raw_status is not None else (default_status or "")).strip()
    if status not in DEVIATION_STATUSES:
        raise ValueError(
            f"Invalid status '{status}'. Allowed values: "
            f"{', '.join(DEVIATION_STATUSES)}."
        )

    return {
        "title": title,
        "description": description,
        "deviation_date": deviation_date,
        "category": category,
        "severity": severity,
        "status": status,
        "area_or_equipment": str(raw_data.get("area_or_equipment") or "").strip(),
        "product_or_batch": str(raw_data.get("product_or_batch") or "").strip(),
        "immediate_action": str(raw_data.get("immediate_action") or "").strip(),
    }


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a sqlite3.Row into a plain dictionary."""
    return {column: row[column] for column in DEVIATION_COLUMNS}


def _escape_like_term(term: str) -> str:
    """Escape SQL LIKE wildcard characters so search matches literal text."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _insert_deviation_row(
    conn: sqlite3.Connection,
    normalized: dict[str, str],
    timestamp: str,
) -> int:
    """Insert a validated deviation payload and return its generated row ID."""
    cursor = conn.execute(
        _INSERT_DEVIATION_SQL,
        (
            normalized["title"],
            normalized["description"],
            normalized["deviation_date"],
            normalized["category"],
            normalized["severity"],
            normalized["status"],
            normalized["area_or_equipment"],
            normalized["product_or_batch"],
            normalized["immediate_action"],
            timestamp,
            timestamp,
        ),
    )
    if cursor.lastrowid is None:
        raise RuntimeError("SQLite did not return an ID for the inserted deviation.")
    return int(cursor.lastrowid)


def init_db(db_path: str | Path | None = None) -> Path:
    """Ensure the SQLite database file and deviations table exist.

    Never drops or deletes existing tables or records.
    """
    resolved = _resolve_db_path(db_path)
    with _get_connection(resolved) as conn:
        conn.execute(_CREATE_DEVIATIONS_TABLE_SQL)
    return resolved


def seed_sample_deviations(db_path: str | Path | None = None) -> int:
    """Seed sample deviation records only when the deviations table is empty.

    Returns the number of inserted records (0 if existing records are present).
    """
    resolved = init_db(db_path)
    with _get_connection(resolved) as conn:
        row = conn.execute("SELECT COUNT(*) AS total FROM deviations;").fetchone()
        if row is not None and int(row["total"]) > 0:
            return 0

        timestamp = _utc_now_iso()
        inserted = 0
        for sample in SAMPLE_DEVIATIONS:
            normalized = _validate_and_normalize_payload(sample)
            _insert_deviation_row(conn, normalized, timestamp)
            inserted += 1
        return inserted


def create_deviation(
    data: dict[str, Any],
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Validate and insert a new deviation record, returning the saved record."""
    resolved = init_db(db_path)
    normalized = _validate_and_normalize_payload(data)
    timestamp = _utc_now_iso()

    with _get_connection(resolved) as conn:
        new_id = _insert_deviation_row(conn, normalized, timestamp)
        row = conn.execute(
            f"SELECT {_SELECT_COLUMNS_SQL} FROM deviations WHERE id = ?;",
            (new_id,),
        ).fetchone()

    if row is None:
        raise RuntimeError("Failed to retrieve newly created deviation record.")
    return _row_to_dict(row)


def get_all_deviations(
    status: str | None = None,
    search: str | None = None,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Return stored deviations ordered newest first, with optional filters."""
    resolved = init_db(db_path)
    clauses: list[str] = []
    params: list[Any] = []

    if status is not None and status.strip():
        clauses.append("status = ?")
        params.append(status.strip())

    if search is not None and search.strip():
        pattern = f"%{_escape_like_term(search.strip())}%"
        clauses.append(
            "("
            "CAST(id AS TEXT) LIKE ? ESCAPE '\\' "
            "OR title LIKE ? ESCAPE '\\' "
            "OR description LIKE ? ESCAPE '\\' "
            "OR category LIKE ? ESCAPE '\\' "
            "OR area_or_equipment LIKE ? ESCAPE '\\' "
            "OR product_or_batch LIKE ? ESCAPE '\\'"
            ")"
        )
        params.extend([pattern] * 6)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = (
        f"SELECT {_SELECT_COLUMNS_SQL} FROM deviations "
        f"{where_sql} "
        "ORDER BY deviation_date DESC, id DESC;"
    )

    with _get_connection(resolved) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_dict(row) for row in rows]


def get_deviation(
    deviation_id: int | str,
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    """Return a single deviation record by ID, or None if not found."""
    resolved = init_db(db_path)
    parsed_id = _coerce_id(deviation_id)
    if parsed_id is None:
        return None

    with _get_connection(resolved) as conn:
        row = conn.execute(
            f"SELECT {_SELECT_COLUMNS_SQL} FROM deviations WHERE id = ?;",
            (parsed_id,),
        ).fetchone()
    return _row_to_dict(row) if row is not None else None


def update_deviation(
    deviation_id: int | str,
    updates: dict[str, Any],
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    """Update editable fields for an existing deviation and refresh updated_at.

    Returns the updated record dict, or None if no matching record exists.
    """
    if not isinstance(updates, dict):
        raise ValueError("Deviation updates must be a dictionary.")

    resolved = init_db(db_path)
    parsed_id = _coerce_id(deviation_id)
    if parsed_id is None:
        return None

    with _get_connection(resolved) as conn:
        existing_row = conn.execute(
            f"SELECT {_SELECT_COLUMNS_SQL} FROM deviations WHERE id = ?;",
            (parsed_id,),
        ).fetchone()
        if existing_row is None:
            return None

        merged = _row_to_dict(existing_row)
        for field in EDITABLE_FIELDS:
            if field in updates:
                merged[field] = updates[field]

        normalized = _validate_and_normalize_payload(merged, default_status=None)
        updated_at = _utc_now_iso()

        conn.execute(
            """
            UPDATE deviations
            SET title = ?,
                description = ?,
                deviation_date = ?,
                category = ?,
                severity = ?,
                status = ?,
                area_or_equipment = ?,
                product_or_batch = ?,
                immediate_action = ?,
                updated_at = ?
            WHERE id = ?;
            """,
            (
                normalized["title"],
                normalized["description"],
                normalized["deviation_date"],
                normalized["category"],
                normalized["severity"],
                normalized["status"],
                normalized["area_or_equipment"],
                normalized["product_or_batch"],
                normalized["immediate_action"],
                updated_at,
                parsed_id,
            ),
        )

        updated_row = conn.execute(
            f"SELECT {_SELECT_COLUMNS_SQL} FROM deviations WHERE id = ?;",
            (parsed_id,),
        ).fetchone()

    return _row_to_dict(updated_row) if updated_row is not None else None
