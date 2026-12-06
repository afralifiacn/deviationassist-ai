"""Unit tests for services/pdf_export.py."""

from __future__ import annotations

import re
import zlib
from pathlib import Path

from services import pdf_export, report_service


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """Decompress FlateDecode PDF streams and collect literal text strings for assertions."""
    chunks: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, re.DOTALL):
        raw_stream = match.group(1)
        try:
            decoded = zlib.decompress(raw_stream).decode("latin-1", errors="replace")
        except zlib.error:
            decoded = raw_stream.decode("latin-1", errors="replace")
        chunks.append(decoded)
    combined = "\n".join(chunks)
    literals = [
        item.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
        for item in re.findall(r"\(((?:\\.|[^\\()])*)\)", combined)
    ]
    return combined + "\n" + "".join(literals)


def test_generate_report_pdf_returns_valid_pdf_bytes_and_sections() -> None:
    report = report_service.build_report_from_deviation(
        "DEV-SAMPLE-001", use_mock_fallback=True
    )
    report["sections"]["deviation_details"]["user_reviewed"] = True

    pdf_bytes = pdf_export.generate_report_pdf(report)

    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 800

    text = _extract_pdf_text(pdf_bytes)
    for expected in (
        "Draft - Preliminary",
        "Deviation Details",
        "Incident Summary",
        "Potential Contributing Factors",
        "5 Whys Root Cause Analysis",
        "Corrective Actions",
        "Preventive Actions",
        "[User Reviewed]",
        "[AI Suggestion - Pending User Review]",
        "AI Usage Disclaimer",
        "preliminary recommendations only",
        "does not guarantee GMP compliance",
    ):
        assert expected in text


def test_generate_report_pdf_formats_structured_saved_rca_cleanly() -> None:
    saved_rca = {
        "deviation_id": "1",
        "method": "5 Whys",
        "problem_statement": "Inlet air temperature rose to 68C.",
        "whys": [
            {
                "step": 1,
                "question": "Why did inlet temperature exceed 60C?",
                "answer": "Heater loop stayed energized.",
                "evidence": "BMS trend log",
            }
        ],
        "proposed_root_cause": "Sensor calibration drift.",
        "notes": "Requires QA verification.",
        "status": "Preliminary \u2014 Pending QA Review",
        "is_confirmed": False,
        "reviewed_by_user": True,
        "saved_at": "2026-12-05T14:00:00+00:00",
        "used_investigation_findings": True,
    }
    report = report_service.build_report_from_deviation(1, rca_entry={"saved": saved_rca})
    pdf_bytes = pdf_export.generate_report_pdf(report)

    assert pdf_bytes.startswith(b"%PDF")
    text = _extract_pdf_text(pdf_bytes)
    for expected in (
        "Method: 5 Whys",
        "RCA Status: Preliminary -- Pending QA Review",
        "Problem Statement: Inlet air temperature rose to 68C.",
        "Why 1: Why did inlet temperature exceed 60C?",
        "Answer: Heater loop stayed energized.",
        "Evidence: BMS trend log",
        "Proposed Root Cause (Preliminary - Not Confirmed):",
        "Sensor calibration drift.",
        "Notes: Requires QA verification.",
        "Used Reviewed Investigation Findings: Yes",
        "[User Reviewed]",
        "Not yet available",
    ):
        assert expected in text


def test_generate_report_pdf_handles_empty_and_missing_sections() -> None:
    minimal_report = {
        "id": 7,
        "deviation_id": "DEV-EMPTY-001",
        "title": "Minimal Empty Report",
        "created_at": "2026-12-06T00:00:00+00:00",
        "status": "Draft - Preliminary",
        "sections": {
            "deviation_details": {
                "content": {},
                "source": "user_input",
                "user_reviewed": False,
            },
            "incident_summary": {
                "content": "   ",
                "source": "ai_suggestion",
                "user_reviewed": False,
            },
        },
    }

    pdf_bytes = pdf_export.generate_report_pdf(minimal_report)

    assert pdf_bytes.startswith(b"%PDF")
    text = _extract_pdf_text(pdf_bytes)
    assert "Minimal Empty Report" in text
    assert "Not yet available" in text
    assert "Preventive Actions" in text


def test_generate_report_pdf_sanitizes_unicode_without_latin1_crash() -> None:
    report = {
        "deviation_id": "DEV-UNICODE-001",
        "title": "Smart Quotes \u201cExcursion\u201d \u2014 Tablet Coater \u2192 Review",
        "created_at": "2026-12-06",
        "status": "Draft - Preliminary",
        "sections": {
            "deviation_details": {
                "content": {
                    "title": "Coater \u2018Pan #1\u2019 \u2013 Temp \u2265 68\u00b0C",
                    "description": "Bullet \u2022 Ellipsis\u2026 Emoji \U0001f48a non-latin \u4e2d\u6587",
                },
                "source": "user_input",
                "user_reviewed": True,
            },
            "incident_summary": {
                "content": "Summary with em\u2014dash and \u201csmart quotes\u201d.",
                "source": "ai_suggestion",
                "user_reviewed": False,
            },
        },
    }

    pdf_bytes = pdf_export.generate_report_pdf(report)

    assert pdf_bytes.startswith(b"%PDF")
    text = _extract_pdf_text(pdf_bytes)
    assert 'Smart Quotes "Excursion" -- Tablet Coater -> Review' in text
    assert 'Summary with em--dash and "smart quotes".' in text


def test_generate_report_pdf_blocks_approved_or_gmp_status_claims(tmp_path: Path) -> None:
    db_path = tmp_path / "pdf_roundtrip.db"
    saved = report_service.save_report(
        report_service.build_report_from_deviation("DEV-SAMPLE-002", use_mock_fallback=True),
        db_path=db_path,
    )
    tampered = dict(saved)
    tampered["status"] = "Approved and GMP Confirmed"

    pdf_bytes = pdf_export.generate_report_pdf(tampered)
    text = _extract_pdf_text(pdf_bytes)

    assert "Status: Draft - Preliminary" in text
    assert "Approved and GMP Confirmed" not in text
