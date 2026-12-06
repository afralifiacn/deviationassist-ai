"""Unit tests for services.database using isolated temporary SQLite databases."""

from __future__ import annotations

from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3

import pytest

from services import ai_service, database


def _valid_payload(**overrides: object) -> dict[str, object]:
    """Build a valid deviation payload for tests."""
    payload: dict[str, object] = {
        "title": "Purified water loop conductivity spike",
        "description": (
            "Online conductivity sensor on Purified Water Loop B recorded "
            "1.8 uS/cm for 12 minutes exceeding the 1.3 uS/cm alert limit."
        ),
        "deviation_date": "2026-12-01",
        "category": "Equipment",
        "severity": "Major",
        "status": "Open",
        "area_or_equipment": "PW Loop B / Sensor AIT-104",
        "product_or_batch": "Purified Water / Lot PW-20261201",
        "immediate_action": "Point-of-use valves closed and QA notified.",
    }
    payload.update(overrides)
    return payload


def test_init_db_creates_schema_and_preserves_existing_data(tmp_path: Path) -> None:
    db_file = tmp_path / "nested" / "test.db"

    returned_path = database.init_db(db_file)
    assert returned_path == db_file
    assert db_file.exists()

    with closing(sqlite3.connect(db_file)) as conn:
        cols = [row[1] for row in conn.execute("PRAGMA table_info(deviations);").fetchall()]
    assert cols == list(database.DEVIATION_COLUMNS)

    created = database.create_deviation(_valid_payload(), db_path=db_file)

    # Repeated init_db calls must not drop or recreate existing records.
    database.init_db(db_file)
    database.init_db(db_file)

    records = database.get_all_deviations(db_path=db_file)
    assert len(records) == 1
    assert records[0]["id"] == created["id"]
    assert records[0]["title"] == created["title"]


def test_default_db_path_resolution_can_be_isolated(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    isolated_default = tmp_path / "isolated_default.db"
    monkeypatch.setattr(database, "DEFAULT_DB_PATH", isolated_default)

    created = database.create_deviation(_valid_payload())
    assert isolated_default.exists()
    assert database.get_deviation(created["id"]) is not None


def test_seed_sample_deviations_is_idempotent_and_non_destructive(tmp_path: Path) -> None:
    db_file = tmp_path / "seed.db"

    inserted_first = database.seed_sample_deviations(db_path=db_file)
    assert inserted_first == len(database.SAMPLE_DEVIATIONS)

    # Calling again when records exist must insert 0 rows and not duplicate data.
    inserted_second = database.seed_sample_deviations(db_path=db_file)
    assert inserted_second == 0

    all_records = database.get_all_deviations(db_path=db_file)
    assert len(all_records) == len(database.SAMPLE_DEVIATIONS)

    # Seeding on a DB that already has user-created records must not add samples.
    user_db = tmp_path / "user_first.db"
    user_record = database.create_deviation(_valid_payload(), db_path=user_db)
    assert database.seed_sample_deviations(db_path=user_db) == 0
    user_records = database.get_all_deviations(db_path=user_db)
    assert [r["id"] for r in user_records] == [user_record["id"]]


def test_create_get_and_update_deviation_lifecycle(tmp_path: Path) -> None:
    db_file = tmp_path / "crud.db"

    created = database.create_deviation(
        _valid_payload(
            deviation_date=date(2026, 12, 2),
            area_or_equipment=None,
            product_or_batch="  Batch X-01  ",
            immediate_action=None,
        ),
        db_path=db_file,
    )

    assert isinstance(created["id"], int)
    assert created["deviation_date"] == "2026-12-02"
    assert created["area_or_equipment"] == ""
    assert created["product_or_batch"] == "Batch X-01"
    assert created["immediate_action"] == ""
    assert created["created_at"]
    assert created["updated_at"] == created["created_at"]

    # Retrieve by int and str IDs.
    fetched_int = database.get_deviation(created["id"], db_path=db_file)
    fetched_str = database.get_deviation(str(created["id"]), db_path=db_file)
    fetched_spaced_str = database.get_deviation(f"  {created['id']}  ", db_path=db_file)
    assert fetched_int == created
    assert fetched_str == created
    assert fetched_spaced_str == created

    # Update using string ID and attempt to overwrite immutable fields.
    updated = database.update_deviation(
        str(created["id"]),
        {
            "id": 999,
            "created_at": "1999-01-01T00:00:00+00:00",
            "status": "Under Investigation",
            "severity": "Critical",
            "immediate_action": "Loop sanitized and re-tested.",
        },
        db_path=db_file,
    )
    assert updated is not None
    assert updated["id"] == created["id"]
    assert updated["created_at"] == created["created_at"]
    assert updated["status"] == "Under Investigation"
    assert updated["severity"] == "Critical"
    assert updated["immediate_action"] == "Loop sanitized and re-tested."
    assert updated["title"] == created["title"]
    assert updated["updated_at"] >= created["updated_at"]

    # Update via integer ID as well.
    closed = database.update_deviation(
        created["id"],
        {"status": "Closed"},
        db_path=db_file,
    )
    assert closed is not None
    assert closed["status"] == "Closed"


@pytest.mark.parametrize("bad_id", [0, -5, "0", "-1", "abc", "", "DEV-1", True])
def test_get_and_update_with_invalid_or_missing_ids_return_none(
    tmp_path: Path,
    bad_id: object,
) -> None:
    db_file = tmp_path / "missing_ids.db"
    database.init_db(db_file)

    assert database.get_deviation(bad_id, db_path=db_file) is None  # type: ignore[arg-type]
    assert database.update_deviation(bad_id, {"status": "Closed"}, db_path=db_file) is None  # type: ignore[arg-type]
    assert database.get_deviation(9999, db_path=db_file) is None
    assert database.update_deviation(9999, {"status": "Closed"}, db_path=db_file) is None


@pytest.mark.parametrize(
    ("overrides", "error_fragment"),
    [
        ({"title": "   "}, "title is required"),
        ({"description": ""}, "description is required"),
        ({"description": "Too short"}, "at least 15 characters"),
        ({"deviation_date": ""}, "date is required"),
        ({"deviation_date": "12/01/2026"}, "YYYY-MM-DD"),
        ({"category": "UnknownCategory"}, "Invalid category"),
        ({"severity": "Extreme"}, "Invalid severity"),
        ({"status": "Approved"}, "Invalid status"),
    ],
)
def test_create_deviation_validation_errors(
    tmp_path: Path,
    overrides: dict[str, object],
    error_fragment: str,
) -> None:
    db_file = tmp_path / "validation.db"

    with pytest.raises(ValueError, match=error_fragment):
        database.create_deviation(_valid_payload(**overrides), db_path=db_file)

    assert database.get_all_deviations(db_path=db_file) == []


def test_update_deviation_validation_preserves_original_record(tmp_path: Path) -> None:
    db_file = tmp_path / "update_validation.db"
    created = database.create_deviation(_valid_payload(), db_path=db_file)

    with pytest.raises(ValueError, match="at least 15 characters"):
        database.update_deviation(created["id"], {"description": "short"}, db_path=db_file)

    with pytest.raises(ValueError, match="Invalid status"):
        database.update_deviation(created["id"], {"status": None}, db_path=db_file)

    with pytest.raises(ValueError, match="must be a dictionary"):
        database.update_deviation(created["id"], "bad", db_path=db_file)  # type: ignore[arg-type]

    assert database.get_deviation(created["id"], db_path=db_file) == created


def test_status_and_search_filters_including_like_escaping(tmp_path: Path) -> None:
    db_file = tmp_path / "filters.db"
    database.seed_sample_deviations(db_path=db_file)
    special = database.create_deviation(
        _valid_payload(
            title="100% inspection alert on Vial_Line_2",
            description="Check weighing showed 100% reject rate on Vial_Line_2 during startup.",
            status="Open",
            category="Process",
            area_or_equipment="Vial_Line_2",
            product_or_batch="Cefazolin 1g / Batch C-77",
        ),
        db_path=db_file,
    )
    control = database.create_deviation(
        _valid_payload(
            title="100 units inspected on Vial Line 2",
            description="Control batch check on Vial Line 2 with 100 units verified.",
            status="Open",
            category="Process",
            area_or_equipment="Vial Line 2",
            product_or_batch="Cefazolin 1g / Batch C-78",
        ),
        db_path=db_file,
    )

    open_records = database.get_all_deviations(status="Open", db_path=db_file)
    assert all(r["status"] == "Open" for r in open_records)
    assert {special["id"], control["id"]}.issubset({r["id"] for r in open_records})

    # Combined status + search filter (case-insensitive substring match).
    paracetamol_open = database.get_all_deviations(
        status="Open",
        search="paracetamol",
        db_path=db_file,
    )
    assert paracetamol_open == []

    paracetamol_investigating = database.get_all_deviations(
        status="Under Investigation",
        search="paracetamol",
        db_path=db_file,
    )
    assert len(paracetamol_investigating) == 1
    assert "Paracetamol" in paracetamol_investigating[0]["product_or_batch"]

    # Search by numeric ID as string.
    by_id = database.get_all_deviations(search=str(special["id"]), db_path=db_file)
    assert any(r["id"] == special["id"] for r in by_id)

    # SQL LIKE wildcards '%' and '_' must match literally, not as wildcards.
    percent_matches = database.get_all_deviations(search="100%", db_path=db_file)
    assert [r["id"] for r in percent_matches] == [special["id"]]
    underscore_matches = database.get_all_deviations(search="Vial_Line_2", db_path=db_file)
    assert [r["id"] for r in underscore_matches] == [special["id"]]


def test_database_records_compatible_with_ai_service_normalize(tmp_path: Path) -> None:
    db_file = tmp_path / "ai_compat.db"
    database.seed_sample_deviations(db_path=db_file)
    created = database.create_deviation(_valid_payload(), db_path=db_file)

    all_records = database.get_all_deviations(db_path=db_file)
    assert any(r["id"] == created["id"] for r in all_records)

    for record in all_records:
        normalized, warnings, missing = ai_service._normalize_deviation(record)
        assert missing == []
        assert warnings == []
        assert normalized is not None
        assert normalized["id"] == record["id"]
        assert normalized["title"] == record["title"]
        assert normalized["description"] == record["description"]
        assert normalized["deviation_date"] == record["deviation_date"]
        assert normalized["category"] == record["category"]
        assert normalized["severity"] == record["severity"]
        assert normalized["status"] == record["status"]
        assert normalized["area_or_equipment"] == record["area_or_equipment"]
        assert normalized["product_or_batch"] == record["product_or_batch"]
        assert normalized["immediate_action"] == record["immediate_action"]
