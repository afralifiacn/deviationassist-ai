"""PDF export service for DeviationAssist AI using fpdf2.

Generates structured preliminary investigation report PDFs from report
dictionaries produced by `services/report_service.py`.

Every section explicitly displays its provenance and review status
(e.g., `[AI Suggestion - Pending User Review]` vs `[User Reviewed]`),
renders `"Not yet available"` for empty sections, safely sanitizes Unicode
text for Latin-1 core PDF fonts, and appends the full AI Usage Disclaimer
from README.md Section 7 at the end of the document.
"""

from __future__ import annotations

import json
from typing import Any

from fpdf import FPDF

from services.report_service import (
    DEFAULT_REPORT_STATUS,
    FORBIDDEN_STATUS_TERMS,
    REPORT_SECTIONS,
    format_section_status_label,
    is_section_empty,
)

AI_USAGE_DISCLAIMER = (
    "AI-generated investigation summaries, contributing factors, root cause analysis "
    "assistance, and CAPA suggestions are preliminary recommendations only.\n\n"
    "Users must review and verify all generated outputs.\n\n"
    "DeviationAssist AI does not replace qualified QA personnel, official investigation "
    "procedures, or a validated pharmaceutical Quality Management System (QMS).\n\n"
    "The application does not guarantee GMP compliance and does not provide automatic "
    "approval of investigations or CAPA."
)

_UNICODE_REPLACEMENTS: dict[str, str] = {
    "\u2014": "--",  # em dash
    "\u2013": "-",   # en dash
    "\u2212": "-",   # minus sign
    "\u2018": "'",   # left single quotation mark
    "\u2019": "'",   # right single quotation mark
    "\u201a": "'",   # single low-9 quotation mark
    "\u201b": "'",   # single high-reversed-9 quotation mark
    "\u2032": "'",   # prime
    "\u201c": '"',   # left double quotation mark
    "\u201d": '"',   # right double quotation mark
    "\u201e": '"',   # double low-9 quotation mark
    "\u201f": '"',   # double high-reversed-9 quotation mark
    "\u2033": '"',   # double prime
    "\u2022": "-",   # bullet
    "\u2023": "-",   # triangular bullet
    "\u2043": "-",   # hyphen bullet
    "\u25e6": "-",   # white bullet
    "\u2026": "...", # horizontal ellipsis
    "\u2192": "->",  # rightwards arrow
    "\u21b3": "->",  # downwards arrow with tip rightwards
    "\u2794": "->",  # heavy wide-headed rightwards arrow
    "\u2264": "<=",  # less-than or equal to
    "\u2265": ">=",  # greater-than or equal to
    "\u2260": "!=",  # not equal to
    "\u00a0": " ",   # non-breaking space
    "\u2002": " ",   # en space
    "\u2003": " ",   # em space
    "\u2009": " ",   # thin space
    "\u200b": "",    # zero width space
    "\ufeff": "",    # BOM / zero width no-break space
}


def sanitize_for_latin1(text: Any) -> str:
    """Sanitize arbitrary text so fpdf2 core fonts never fail on Latin-1 encoding."""
    if text is None:
        return ""
    cleaned = str(text)
    for src, dst in _UNICODE_REPLACEMENTS.items():
        cleaned = cleaned.replace(src, dst)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    return cleaned.encode("latin-1", errors="replace").decode("latin-1")


def _safe_report_status(raw_status: Any) -> str:
    """Return a safe preliminary status string without approval/GMP claims."""
    cleaned = sanitize_for_latin1(raw_status).strip()
    if not cleaned:
        return DEFAULT_REPORT_STATUS
    lowered = cleaned.lower()
    if any(term in lowered for term in FORBIDDEN_STATUS_TERMS):
        return DEFAULT_REPORT_STATUS
    return cleaned


def _extract_sections(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Extract normalized section containers from a report dictionary."""
    raw_sections = report.get("sections")
    if not isinstance(raw_sections, dict):
        raw_content = report.get("content_json")
        if isinstance(raw_content, str) and raw_content.strip():
            try:
                parsed = json.loads(raw_content)
                if isinstance(parsed, dict):
                    raw_sections = parsed.get("sections") if "sections" in parsed else parsed
            except json.JSONDecodeError:
                raw_sections = {}
        elif isinstance(raw_content, dict):
            raw_sections = raw_content.get("sections") if "sections" in raw_content else raw_content
        else:
            raw_sections = {}

    if not isinstance(raw_sections, dict):
        raw_sections = {}

    extracted: dict[str, dict[str, Any]] = {}
    for key, label, default_source in REPORT_SECTIONS:
        raw_sec = raw_sections.get(key)
        if not isinstance(raw_sec, dict) and key in report:
            raw_sec = report.get(key)

        if isinstance(raw_sec, dict) and (
            "content" in raw_sec or "source" in raw_sec or "user_reviewed" in raw_sec
        ):
            extracted[key] = {
                "title": str(raw_sec.get("title") or label),
                "content": raw_sec.get("content", ""),
                "source": str(raw_sec.get("source") or default_source),
                "user_reviewed": bool(raw_sec.get("user_reviewed", False)),
            }
        else:
            extracted[key] = {
                "title": label,
                "content": raw_sec if raw_sec is not None else "",
                "source": default_source,
                "user_reviewed": False,
            }
    return extracted


def _format_deviation_details(content: Any) -> str:
    if is_section_empty(content):
        return "Not yet available"
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, dict):
        field_order = (
            ("id", "Deviation ID"),
            ("deviation_id", "Deviation ID"),
            ("title", "Title"),
            ("deviation_date", "Deviation Date"),
            ("date", "Deviation Date"),
            ("category", "Category"),
            ("severity", "Severity"),
            ("status", "Deviation Status"),
            ("area_or_equipment", "Area / Equipment"),
            ("product_or_batch", "Product / Batch"),
            ("immediate_action", "Immediate Action Taken"),
            ("description", "Description"),
            ("created_at", "Created At"),
            ("updated_at", "Updated At"),
        )
        seen_labels: set[str] = set()
        lines: list[str] = []
        for key, label in field_order:
            if label in seen_labels:
                continue
            val = str(content.get(key) or "").strip()
            if val:
                seen_labels.add(label)
                lines.append(f"{label}: {val}")
        for key, raw_val in content.items():
            if key in {k for k, _ in field_order}:
                continue
            val = str(raw_val or "").strip()
            if val:
                lines.append(f"{key.replace('_', ' ').title()}: {val}")
        return "\n".join(lines) if lines else "Not yet available"
    return str(content)


def _format_incident_summary(content: Any) -> str:
    if is_section_empty(content):
        return "Not yet available"
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, dict):
        lines: list[str] = []
        summary = str(content.get("summary") or "").strip()
        if summary:
            lines.append(summary)
        facts = content.get("key_facts_observed") or []
        if isinstance(facts, list) and facts:
            if lines:
                lines.append("")
            lines.append("Key Facts Observed:")
            lines.extend(f"- {str(item).strip()}" for item in facts if str(item).strip())
        return "\n".join(lines).strip() or "Not yet available"
    if isinstance(content, list):
        lines = [f"- {str(item).strip()}" for item in content if str(item).strip()]
        return "\n".join(lines) if lines else "Not yet available"
    return str(content)


def _format_contributing_factors(content: Any) -> str:
    if is_section_empty(content):
        return "Not yet available"
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        lines: list[str] = []
        for item in content:
            if isinstance(item, dict):
                category = str(item.get("category") or "General").strip()
                factor = str(item.get("factor") or "").strip()
                basis = str(item.get("basis_in_input") or "").strip()
                if factor:
                    line = f"- [{category}] {factor}"
                    if basis:
                        line += f" (Basis: {basis})"
                    lines.append(line)
            elif str(item or "").strip():
                lines.append(f"- {str(item).strip()}")
        return "\n".join(lines) if lines else "Not yet available"
    return str(content)


def _format_five_whys(content: Any) -> str:
    if is_section_empty(content):
        return "Not yet available"
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, dict):
        lines: list[str] = []
        method = str(content.get("method") or "").strip()
        if method:
            lines.append(f"Method: {method}")
        rca_status = str(content.get("status") or "").strip()
        if rca_status:
            safe_rca_status = _safe_report_status(rca_status)
            lines.append(f"RCA Status: {safe_rca_status}")
        problem = str(content.get("problem_statement") or "").strip()
        if problem:
            lines.append(f"Problem Statement: {problem}")
        whys = content.get("whys") or []
        if isinstance(whys, list):
            for idx, why in enumerate(whys, start=1):
                if not isinstance(why, dict):
                    continue
                step = why.get("step") or idx
                q = str(why.get("question") or "").strip()
                a = str(why.get("answer") or "").strip()
                ev = str(why.get("evidence") or "").strip()
                if q or a or ev:
                    lines.append(f"Why {step}: {q or '(Question not specified)'}")
                    if a:
                        lines.append(f"  Answer: {a}")
                    if ev:
                        lines.append(f"  Evidence: {ev}")
        proposed_rc = str(content.get("proposed_root_cause") or "").strip()
        if proposed_rc:
            lines.append("Proposed Root Cause (Preliminary - Not Confirmed):")
            lines.append(f"  {proposed_rc}")
        notes = str(content.get("notes") or "").strip()
        if notes:
            lines.append(f"Notes: {notes}")
        saved_at = str(content.get("saved_at") or "").strip()
        if saved_at:
            lines.append(f"RCA Saved At: {saved_at}")
        if "used_investigation_findings" in content and content.get("used_investigation_findings"):
            lines.append("Used Reviewed Investigation Findings: Yes")
        return "\n".join(lines) if lines else "Not yet available"
    if isinstance(content, list):
        lines = [f"- {str(item).strip()}" for item in content if str(item).strip()]
        return "\n".join(lines) if lines else "Not yet available"
    return str(content)


def _format_actions(content: Any) -> str:
    if is_section_empty(content):
        return "Not yet available"
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        lines: list[str] = []
        for idx, item in enumerate(content, start=1):
            if isinstance(item, dict):
                action = str(item.get("action") or "").strip()
                target = str(item.get("target") or "").strip()
                if action:
                    line = f"{idx}. {action}"
                    if target:
                        line += f" (Target: {target})"
                    lines.append(line)
            elif str(item or "").strip():
                lines.append(f"{idx}. {str(item).strip()}")
        return "\n".join(lines) if lines else "Not yet available"
    return str(content)


def format_section_content(section_key: str, content: Any) -> str:
    """Format a report section's content cleanly into plain text for display or PDF."""
    if section_key == "deviation_details":
        return _format_deviation_details(content)
    if section_key == "incident_summary":
        return _format_incident_summary(content)
    if section_key == "potential_contributing_factors":
        return _format_contributing_factors(content)
    if section_key == "five_whys_analysis":
        return _format_five_whys(content)
    if section_key in ("corrective_actions", "preventive_actions"):
        return _format_actions(content)
    return "Not yet available" if is_section_empty(content) else str(content).strip()


class _InvestigationReportPDF(FPDF):
    """Custom FPDF subclass with clean header/footer for preliminary reports."""

    def header(self) -> None:
        self.set_y(10)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(90, 98, 110)
        self.set_x(self.l_margin)
        self.cell(
            self.epw,
            5,
            sanitize_for_latin1("DeviationAssist AI - Preliminary Investigation Report (Draft)"),
            align="L",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        line_y = self.get_y() + 1.5
        self.set_draw_color(210, 214, 220)
        self.line(self.l_margin, line_y, self.w - self.r_margin, line_y)
        self.set_y(max(self.t_margin, line_y + 6))

    def footer(self) -> None:
        self.set_y(-14)
        self.set_draw_color(210, 214, 220)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(110, 118, 128)
        self.set_x(self.l_margin)
        self.cell(
            self.epw,
            8,
            sanitize_for_latin1(
                f"Preliminary Decision-Support Output Only | Not Approved / Not Confirmed | Page {self.page_no()}"
            ),
            align="C",
        )


def _write_wrapped(pdf: FPDF, text: str, line_height: float = 5.5) -> None:
    """Write sanitized multi-line text safely at full effective page width."""
    safe_text = sanitize_for_latin1(text)
    for paragraph in safe_text.split("\n"):
        pdf.set_x(pdf.l_margin)
        if not paragraph.strip():
            pdf.ln(2.5)
            continue
        pdf.multi_cell(
            pdf.epw,
            line_height,
            paragraph,
            align="L",
            new_x="LMARGIN",
            new_y="NEXT",
        )


def generate_report_pdf(report: dict[str, Any]) -> bytes:
    """Render an investigation report dictionary into PDF bytes using fpdf2.

    Args:
        report: Report dictionary (as returned by `save_report`, `get_report`, or
            `build_report_from_deviation`).

    Returns:
        Raw PDF file bytes beginning with `%PDF`.
    """
    if not isinstance(report, dict):
        raise ValueError("report must be a dictionary.")

    report_title = sanitize_for_latin1(report.get("title") or "Untitled Investigation Report").strip()
    if not report_title:
        report_title = "Untitled Investigation Report"

    created_date = sanitize_for_latin1(report.get("created_at") or "Not yet available").strip()
    if not created_date:
        created_date = "Not yet available"

    deviation_id = sanitize_for_latin1(report.get("deviation_id") or "Not yet available").strip()
    if not deviation_id:
        deviation_id = "Not yet available"

    status = _safe_report_status(report.get("status"))
    sections = _extract_sections(report)

    pdf = _InvestigationReportPDF(orientation="P", unit="mm", format="A4")
    pdf.set_margins(left=15, top=24, right=15)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    # Report title
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(20, 35, 60)
    _write_wrapped(pdf, report_title, line_height=7.5)
    pdf.ln(2)

    # Metadata block
    pdf.set_fill_color(244, 246, 250)
    pdf.set_draw_color(210, 216, 224)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(40, 48, 60)

    meta_lines = (
        f"Report Title: {report_title}",
        f"Deviation ID: {deviation_id}",
        f"Created Date: {created_date}",
        f"Status: {status}",
    )
    for meta_line in meta_lines:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            pdf.epw,
            6,
            sanitize_for_latin1(meta_line),
            border=0,
            align="L",
            fill=True,
            new_x="LMARGIN",
            new_y="NEXT",
        )
    pdf.ln(5)

    # Structured investigation sections
    for section_key, default_label, _ in REPORT_SECTIONS:
        section = sections.get(section_key) or {}
        heading = sanitize_for_latin1(section.get("title") or default_label)
        status_label = sanitize_for_latin1(format_section_status_label(section))
        body_text = format_section_content(section_key, section.get("content"))

        # Keep section heading + badge together cleanly near page bottom
        if pdf.get_y() > pdf.h - 42:
            pdf.add_page()

        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(25, 55, 100)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(pdf.epw, 6.5, heading, align="L", new_x="LMARGIN", new_y="NEXT")

        pdf.set_font("Helvetica", "B", 9)
        if section.get("user_reviewed"):
            pdf.set_text_color(22, 110, 65)
        elif section.get("source") == "user_input":
            pdf.set_text_color(145, 95, 20)
        else:
            pdf.set_text_color(165, 85, 20)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            pdf.epw,
            5,
            f"Source Status: {status_label}",
            align="L",
            new_x="LMARGIN",
            new_y="NEXT",
        )

        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(35, 35, 40)
        _write_wrapped(pdf, body_text, line_height=5.5)
        pdf.ln(4)

    # Full AI Usage Disclaimer from README.md Section 7 at the end of the PDF
    if pdf.get_y() > pdf.h - 65:
        pdf.add_page()

    pdf.set_draw_color(190, 120, 40)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(140, 65, 15)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.epw, 6, "AI Usage Disclaimer", align="L", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(55, 55, 60)
    _write_wrapped(pdf, AI_USAGE_DISCLAIMER, line_height=5)

    return bytes(pdf.output())
