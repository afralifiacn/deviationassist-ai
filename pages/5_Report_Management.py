"""Report Management page for DeviationAssist AI.

Allows users to:
1. Assemble and preview a preliminary investigation report for a selected
   deviation, integrating data from `services/database.py`, AI Investigation,
   5 Whys Root Cause Analysis (`st.session_state["rca_results"]`), and CAPA,
   with per-section provenance (`AI Suggestion` vs `User Input`) and human
   review checkboxes (`I have reviewed this section`), and save reports to
   SQLite via `services/report_service.py`.
2. Browse saved reports in a Pandas dataframe, inspect full report details,
   and export any saved report as a PDF via `services/pdf_export.py`.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import pandas as pd
import streamlit as st

from services import pdf_export
from services import report_service


def _load_deviations() -> tuple[list[dict[str, Any]], str]:
    """Load deviations via `report_service.load_deviations()`, with session fallback."""
    records, source_mode = report_service.load_deviations()
    if source_mode == "database":
        return records, "database"

    session_records = st.session_state.get("deviations")
    if isinstance(session_records, list) and session_records:
        return [r for r in session_records if isinstance(r, dict)], "session"

    return records, "sample"


def _deviation_key(deviation: dict[str, Any], index: int) -> str:
    raw_id = deviation.get("id")
    if raw_id is not None and str(raw_id).strip():
        return str(raw_id).strip()
    return f"idx-{index}"


def _format_deviation_label(deviation: dict[str, Any], index: int) -> str:
    dev_id = _deviation_key(deviation, index)
    title = str(deviation.get("title") or "Untitled Deviation").strip()
    severity = str(deviation.get("severity") or "").strip()
    return f"[{dev_id}] {title} ({severity})" if severity else f"[{dev_id}] {title}"


def _render_section_card(
    section_key: str,
    section: dict[str, Any],
    *,
    editable_review: bool = False,
    checkbox_key: str | None = None,
) -> bool:
    """Render a single report section with its AI/user provenance label."""
    title = str(section.get("title") or report_service.SECTION_LABELS.get(section_key, section_key))
    reviewed = bool(section.get("user_reviewed", False))
    content_text = pdf_export.format_section_content(section_key, section.get("content"))

    with st.container(border=True):
        if editable_review and checkbox_key is not None:
            reviewed = st.checkbox(
                "I have reviewed this section",
                value=reviewed,
                key=checkbox_key,
            )
            section["user_reviewed"] = reviewed

        status_label = report_service.format_section_status_label(section)
        col_title, col_badge = st.columns([3, 2])
        col_title.markdown(f"**{title}**")
        if reviewed:
            col_badge.success(status_label)
        else:
            col_badge.warning(status_label)

        st.text(content_text)

    return reviewed


def _render_create_tab() -> None:
    """Render the 'Create / Save Report' workflow tab."""
    deviations, source_mode = _load_deviations()
    if source_mode == "sample":
        st.info(
            "Shared database records are not available yet (`services/database.py` "
            "has not implemented `get_all_deviations()`). Displaying built-in sample "
            "deviations for standalone testing."
        )
    elif source_mode == "session":
        st.info(
            "Loaded deviation records from current session state. Persistent "
            "deviation storage is pending `services/database.py`."
        )

    if not deviations:
        st.warning("No deviation records available. Create one in Deviation Management first.")
        return

    keys = [_deviation_key(dev, idx) for idx, dev in enumerate(deviations)]
    labels = {
        _deviation_key(dev, idx): _format_deviation_label(dev, idx)
        for idx, dev in enumerate(deviations)
    }

    preselected_id = st.session_state.get("selected_deviation_id")
    default_index = keys.index(str(preselected_id)) if str(preselected_id) in keys else 0

    selected_key = st.selectbox(
        "Select Deviation Record",
        options=keys,
        index=default_index,
        format_func=lambda k: labels[k],
        key="report_deviation_selector",
    )
    selected_deviation = deviations[keys.index(selected_key)]

    st.session_state["selected_deviation_id"] = selected_key
    st.session_state["selected_deviation_record"] = selected_deviation

    use_mock_fallback = st.checkbox(
        "Include sample mock preview data for missing sections",
        value=False,
        key=f"report_mock_fallback_{selected_key}",
        help=(
            "When unchecked, sections without saved AI Investigation, 5 Whys RCA, "
            "or CAPA data display 'Not yet available'."
        ),
    )

    investigation_entry = (st.session_state.get("ai_investigation_results") or {}).get(str(selected_key))
    rca_entry = (st.session_state.get("rca_results") or {}).get(str(selected_key))
    capa_entry = (st.session_state.get("capa_results") or {}).get(str(selected_key))

    draft_report = report_service.build_report_from_deviation(
        selected_key,
        deviation=selected_deviation,
        investigation_entry=investigation_entry,
        rca_entry=rca_entry,
        capa_entry=capa_entry,
        use_mock_fallback=use_mock_fallback,
    )

    title_key = f"report_title_{selected_key}"
    if title_key not in st.session_state:
        st.session_state[title_key] = draft_report["title"]

    report_title = st.text_input("Report Title", key=title_key)
    st.caption(
        f"Report Status: **{report_service.DEFAULT_REPORT_STATUS}** "
        "(Preliminary draft only — does not confirm root causes, approve CAPAs, "
        "or claim GMP compliance.)"
    )

    st.subheader("Investigation Report Sections Preview & Review")
    sections = draft_report["sections"]
    for section_key, _, _ in report_service.REPORT_SECTIONS:
        _render_section_card(
            section_key,
            sections[section_key],
            editable_review=True,
            checkbox_key=f"report_review_{selected_key}_{section_key}",
        )

    if st.button("Save Report", key=f"save_report_btn_{selected_key}", type="primary"):
        payload = {
            "deviation_id": draft_report["deviation_id"],
            "title": report_title.strip() or draft_report["title"],
            "status": report_service.DEFAULT_REPORT_STATUS,
            "sections": sections,
        }
        saved = report_service.save_report(payload)
        st.session_state["last_saved_report_id"] = saved["id"]
        st.success(
            f"Saved report #{saved['id']} for deviation `{saved['deviation_id']}` "
            f"with status **{saved['status']}**."
        )


def _count_reviewed_sections(report: dict[str, Any]) -> str:
    sections = report.get("sections") or {}
    total = len(report_service.REPORT_SECTIONS)
    reviewed = sum(
        1
        for key, _, _ in report_service.REPORT_SECTIONS
        if bool((sections.get(key) or {}).get("user_reviewed", False))
    )
    return f"{reviewed}/{total}"


def _render_saved_reports_tab() -> None:
    """Render the 'Saved Reports' listing, detail view, and PDF export tab."""
    reports = report_service.list_reports()
    if not reports:
        st.info(
            "No saved reports found yet. Create and save a report in the "
            "'Create / Save Report' tab."
        )
        return

    df = pd.DataFrame(
        [
            {
                "ID": r["id"],
                "Deviation ID": str(r["deviation_id"]),
                "Title": r["title"],
                "Status": r["status"],
                "Reviewed Sections": _count_reviewed_sections(r),
                "Created At": r["created_at"],
                "Updated At": r["updated_at"],
            }
            for r in reports
        ]
    )
    st.subheader("Saved Preliminary Reports")
    st.dataframe(df, use_container_width=True, hide_index=True)

    report_ids = [r["id"] for r in reports]
    report_labels = {
        r["id"]: f"#{r['id']} — [{r['deviation_id']}] {r['title']} ({r['status']})"
        for r in reports
    }
    selected_report_id = st.selectbox(
        "Select a Saved Report to View / Export",
        options=report_ids,
        format_func=lambda rid: report_labels[rid],
        key="saved_report_selector",
    )

    full_report = report_service.get_report(int(selected_report_id))
    if not full_report:
        st.error("Selected report could not be found in the database.")
        return

    st.divider()
    st.subheader(full_report["title"])
    col1, col2, col3 = st.columns(3)
    col1.markdown(f"**Report ID:** `{full_report['id']}`")
    col1.markdown(f"**Deviation ID:** `{full_report['deviation_id']}`")
    col2.markdown(f"**Status:** {full_report['status']}")
    col2.markdown(f"**Reviewed Sections:** {_count_reviewed_sections(full_report)}")
    col3.markdown(f"**Created At:** {full_report['created_at']}")
    col3.markdown(f"**Updated At:** {full_report['updated_at']}")

    pdf_bytes = pdf_export.generate_report_pdf(full_report)
    st.download_button(
        label="Download Report as PDF",
        data=pdf_bytes,
        file_name=f"deviation_report_{full_report['id']}_{full_report['deviation_id']}.pdf",
        mime="application/pdf",
        key=f"download_pdf_{full_report['id']}",
        type="primary",
    )

    st.subheader("Report Contents")
    sections = full_report.get("sections") or {}
    for section_key, _, _ in report_service.REPORT_SECTIONS:
        if section_key in sections:
            _render_section_card(section_key, sections[section_key], editable_review=False)


def render_report_management_page() -> None:
    """Render the Report Management Streamlit page."""
    st.set_page_config(page_title="Report Management — DeviationAssist AI", layout="wide")
    st.title("Report Management")
    st.warning(
        "**AI Usage Disclaimer — Preliminary Decision-Support Only:**\n\n"
        f"{pdf_export.AI_USAGE_DISCLAIMER}"
    )

    tab_create, tab_saved = st.tabs(["Create / Save Report", "Saved Reports"])
    with tab_create:
        _render_create_tab()
    with tab_saved:
        _render_saved_reports_tab()


render_report_management_page()
