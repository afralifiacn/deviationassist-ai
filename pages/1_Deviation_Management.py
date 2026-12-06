"""Deviation Management page for DeviationAssist AI.

Allows users to browse, search, filter, create, edit, and select deviation
records stored in the shared SQLite database (services/database.py). Selecting a
deviation stores its ID and record in st.session_state for downstream
investigation, root cause analysis, CAPA, and reporting pages.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

from services import database, ui

_TABLE_DISPLAY_COLUMNS: tuple[str, ...] = (
    "id",
    "title",
    "deviation_date",
    "category",
    "severity",
    "status",
    "area_or_equipment",
    "product_or_batch",
)

_CREATE_FORM_SUFFIXES: tuple[str, ...] = (
    "title",
    "date",
    "category",
    "severity",
    "status",
    "area",
    "batch",
    "description",
    "immediate_action",
)


def _render_deviation_form_fields(
    key_prefix: str,
    initial: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Render shared deviation form fields and return the submitted values."""
    source = initial or {}
    is_edit = initial is not None

    title = st.text_input(
        "Title *",
        value=str(source.get("title") or "") if is_edit else "",
        key=f"{key_prefix}_title",
        placeholder="Short descriptive title of the deviation",
    )
    col1, col2 = st.columns(2)
    deviation_date = col1.date_input(
        "Deviation Date *",
        value=_parse_iso_date(source.get("deviation_date")) if is_edit else date.today(),
        key=f"{key_prefix}_date",
    )
    category = col2.selectbox(
        "Category *",
        options=database.DEVIATION_CATEGORIES,
        index=_safe_option_index(database.DEVIATION_CATEGORIES, source.get("category")),
        key=f"{key_prefix}_category",
    )

    col3, col4 = st.columns(2)
    severity = col3.selectbox(
        "Severity *",
        options=database.DEVIATION_SEVERITIES,
        index=_safe_option_index(database.DEVIATION_SEVERITIES, source.get("severity")),
        key=f"{key_prefix}_severity",
    )
    status = col4.selectbox(
        "Status *",
        options=database.DEVIATION_STATUSES,
        index=_safe_option_index(database.DEVIATION_STATUSES, source.get("status")),
        key=f"{key_prefix}_status",
    )

    col5, col6 = st.columns(2)
    area_or_equipment = col5.text_input(
        "Area / Equipment",
        value=str(source.get("area_or_equipment") or "") if is_edit else "",
        key=f"{key_prefix}_area",
        placeholder="e.g., Tablet Coater #2",
    )
    product_or_batch = col6.text_input(
        "Product / Batch",
        value=str(source.get("product_or_batch") or "") if is_edit else "",
        key=f"{key_prefix}_batch",
        placeholder="e.g., Paracetamol 500mg / Batch B-204",
    )

    description = st.text_area(
        "Description *",
        value=str(source.get("description") or "") if is_edit else "",
        key=f"{key_prefix}_description",
        height=130,
        placeholder=(
            "Describe what occurred, affected process/equipment, and observed "
            f"impact (minimum {database.MIN_DESCRIPTION_LENGTH} characters)."
        ),
    )
    immediate_action = st.text_area(
        "Immediate Action Taken",
        value=str(source.get("immediate_action") or "") if is_edit else "",
        key=f"{key_prefix}_immediate_action",
        height=90,
        placeholder="e.g., Process paused and affected batch placed on QA hold.",
    )

    return {
        "title": title,
        "deviation_date": deviation_date,
        "category": category,
        "severity": severity,
        "status": status,
        "area_or_equipment": area_or_equipment,
        "product_or_batch": product_or_batch,
        "description": description,
        "immediate_action": immediate_action,
    }


def _format_deviation_label(deviation: dict[str, Any]) -> str:
    """Format a readable label for deviation selectboxes."""
    dev_id = deviation.get("id")
    title = str(deviation.get("title") or "Untitled Deviation").strip()
    severity = str(deviation.get("severity") or "").strip()
    status = str(deviation.get("status") or "").strip()
    details = ", ".join(part for part in (severity, status) if part)
    return f"[{dev_id}] {title} ({details})" if details else f"[{dev_id}] {title}"


def _parse_iso_date(raw_date: Any) -> date:
    """Parse an ISO date string into a date object, falling back to today."""
    try:
        return date.fromisoformat(str(raw_date or "").strip())
    except ValueError:
        return date.today()


def _safe_option_index(options: tuple[str, ...], value: Any) -> int:
    """Return the index of value inside options, or 0 if not present."""
    text = str(value or "").strip()
    return options.index(text) if text in options else 0


def _set_selected_deviation(record: dict[str, Any]) -> None:
    """Store the selected deviation in session state for downstream workflow pages."""
    st.session_state["selected_deviation_id"] = str(record["id"])
    st.session_state["selected_deviation_record"] = record
    st.session_state["sync_edit_selector_to_selected"] = True


def _sync_selected_record_from_db() -> None:
    """Keep selected_deviation_record aligned with the latest database state."""
    selected_id = st.session_state.get("selected_deviation_id")
    if selected_id is None or not str(selected_id).strip():
        return
    latest = database.get_deviation(str(selected_id))
    if latest is not None:
        st.session_state["selected_deviation_id"] = str(latest["id"])
        st.session_state["selected_deviation_record"] = latest


def _render_active_selection_banner() -> None:
    """Display the currently selected investigation deviation if one is set."""
    selected_id = st.session_state.get("selected_deviation_id")
    selected_record = st.session_state.get("selected_deviation_record")
    if selected_id and isinstance(selected_record, dict):
        st.info(
            f"**Selected for Investigation Workflow:** "
            f"[{selected_id}] {selected_record.get('title', 'Untitled')} "
            f"({selected_record.get('severity', 'N/A')} · {selected_record.get('status', 'N/A')}). "
            "Proceed to **AI Investigation** or **Root Cause Analysis** from the sidebar."
        )
    else:
        st.caption(
            "No deviation selected for the investigation workflow yet. "
            "Select a record below or create a new one."
        )


def _render_deviation_details(deviation: dict[str, Any]) -> None:
    """Render structured metadata and incident description for a single deviation."""
    st.subheader("Deviation Details")
    col1, col2, col3 = st.columns(3)
    col1.markdown(f"**Deviation ID:** `{deviation.get('id')}`")
    col1.markdown(f"**Date:** {deviation.get('deviation_date') or 'Not provided'}")
    col2.markdown(f"**Category:** {deviation.get('category') or 'Not provided'}")
    col2.markdown(f"**Severity:** {ui.severity_badge(deviation.get('severity'))}", unsafe_allow_html=True)
    col3.markdown(f"**Status:** {ui.status_badge(deviation.get('status'))}", unsafe_allow_html=True)
    col3.markdown(
        f"**Area / Equipment:** {deviation.get('area_or_equipment') or 'Not provided'}"
    )

    if deviation.get("product_or_batch"):
        st.markdown(f"**Product / Batch:** {deviation['product_or_batch']}")
    if deviation.get("immediate_action"):
        st.markdown(f"**Immediate Action Taken:** {deviation['immediate_action']}")

    st.markdown("**Description:**")
    st.info(str(deviation.get("description") or "No description provided."))
    st.caption(
        f"Created: {deviation.get('created_at', 'N/A')} · "
        f"Last Updated: {deviation.get('updated_at', 'N/A')}"
    )


def _render_records_tab(has_any_records: bool) -> None:
    """Render the searchable/filterable deviation list, detail view, and workflow selector."""
    flash_msg = st.session_state.pop("dev_mgmt_select_flash_success", None)
    if flash_msg:
        st.success(flash_msg)

    filter_col1, filter_col2 = st.columns([2, 1])
    search_query = filter_col1.text_input(
        "Search Deviations",
        key="dev_mgmt_search",
        placeholder="Search by ID, title, description, category, area, or batch...",
    )
    selected_status = filter_col2.selectbox(
        "Filter by Status",
        options=("All",) + database.DEVIATION_STATUSES,
        index=0,
        key="dev_mgmt_status_filter",
    )

    status_arg = None if selected_status == "All" else selected_status
    filtered_records = database.get_all_deviations(
        status=status_arg,
        search=search_query or None,
    )

    if not has_any_records:
        st.info(
            "No deviation records exist yet. Use the **Create Deviation** tab "
            "to record a new deviation."
        )
        return

    if not filtered_records:
        st.info("No deviation records match the current search or status filter.")
        return

    df = pd.DataFrame(filtered_records)
    display_cols = [col for col in _TABLE_DISPLAY_COLUMNS if col in df.columns]
    st.dataframe(
        df[display_cols].rename(
            columns={
                "id": "ID",
                "title": "Title",
                "deviation_date": "Date",
                "category": "Category",
                "severity": "Severity",
                "status": "Status",
                "area_or_equipment": "Area / Equipment",
                "product_or_batch": "Product / Batch",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

    record_ids = [str(rec["id"]) for rec in filtered_records]
    records_by_id = {str(rec["id"]): rec for rec in filtered_records}

    if (
        "dev_mgmt_record_selector" in st.session_state
        and st.session_state["dev_mgmt_record_selector"] not in record_ids
    ):
        del st.session_state["dev_mgmt_record_selector"]

    preselected_id = str(st.session_state.get("selected_deviation_id") or "")
    default_index = record_ids.index(preselected_id) if preselected_id in record_ids else 0

    chosen_id = st.selectbox(
        "Choose a Deviation Record",
        options=record_ids,
        index=default_index,
        format_func=lambda dev_id: _format_deviation_label(records_by_id[dev_id]),
        key="dev_mgmt_record_selector",
    )
    chosen_record = records_by_id[chosen_id]

    if st.button(
        "Select for Investigation Workflow",
        key="dev_mgmt_select_for_workflow_btn",
        type="primary",
    ):
        _set_selected_deviation(chosen_record)
        st.session_state["dev_mgmt_select_flash_success"] = (
            f"Deviation [{chosen_record['id']}] '{chosen_record['title']}' is now "
            "selected for the investigation workflow."
        )
        st.rerun()

    st.divider()
    with ui.card("deviation_details"):
        _render_deviation_details(chosen_record)


def _render_create_tab() -> None:
    """Render the form to create a new deviation record."""
    flash_msg = st.session_state.pop("dev_mgmt_create_flash_success", None)
    if flash_msg:
        st.success(flash_msg)

    if st.session_state.pop("reset_create_form", False):
        for suffix in _CREATE_FORM_SUFFIXES:
            st.session_state.pop(f"create_{suffix}", None)

    st.subheader("Record a New Deviation")
    st.caption(
        "Enter incident details accurately. This page only records deviations and "
        "does not approve or confirm investigation findings."
    )

    with st.form("create_deviation_form", clear_on_submit=False):
        payload = _render_deviation_form_fields("create")
        submitted = st.form_submit_button("Create Deviation", type="primary")

    if submitted:
        try:
            created = database.create_deviation(payload)
        except ValueError as exc:
            st.error(str(exc))
            return

        _set_selected_deviation(created)
        st.session_state["reset_create_form"] = True
        st.session_state["dev_mgmt_create_flash_success"] = (
            f"Deviation [{created['id']}] '{created['title']}' created and "
            "selected for the investigation workflow."
        )
        st.rerun()


def _render_edit_tab(all_records: list[dict[str, Any]]) -> None:
    """Render the form to edit an existing deviation record."""
    flash_msg = st.session_state.pop("dev_mgmt_edit_flash_success", None)
    if flash_msg:
        st.success(flash_msg)

    if not all_records:
        st.info(
            "No deviation records available to edit yet. Use the **Create Deviation** "
            "tab to add one first."
        )
        return

    all_ids = [str(rec["id"]) for rec in all_records]
    records_by_id = {str(rec["id"]): rec for rec in all_records}

    if st.session_state.pop("sync_edit_selector_to_selected", False):
        st.session_state.pop("dev_mgmt_edit_selector", None)
    elif (
        "dev_mgmt_edit_selector" in st.session_state
        and st.session_state["dev_mgmt_edit_selector"] not in all_ids
    ):
        del st.session_state["dev_mgmt_edit_selector"]

    preselected_id = str(st.session_state.get("selected_deviation_id") or "")
    default_index = all_ids.index(preselected_id) if preselected_id in all_ids else 0

    edit_id = st.selectbox(
        "Select Deviation to Edit",
        options=all_ids,
        index=default_index,
        format_func=lambda dev_id: _format_deviation_label(records_by_id[dev_id]),
        key="dev_mgmt_edit_selector",
    )
    record = records_by_id[edit_id]

    with st.form(f"edit_deviation_form_{edit_id}", clear_on_submit=False):
        payload = _render_deviation_form_fields(f"edit_{edit_id}", initial=record)
        submitted = st.form_submit_button("Save Changes", type="primary")

    if submitted:
        try:
            updated = database.update_deviation(edit_id, payload)
        except ValueError as exc:
            st.error(str(exc))
            return

        if updated is None:
            st.error("Deviation record could not be found in the database.")
            return

        if str(st.session_state.get("selected_deviation_id") or "") == str(updated["id"]):
            st.session_state["selected_deviation_record"] = updated

        st.session_state["dev_mgmt_edit_flash_success"] = (
            f"Updated deviation [{updated['id']}] '{updated['title']}'."
        )
        st.rerun()


def render_deviation_management_page() -> None:
    """Render the Deviation Management workflow page."""
    st.set_page_config(
        page_title="Deviation Management — DeviationAssist AI",
        layout="wide",
        page_icon=ui.PAGE_ICON,
    )
    ui.apply_theme()
    ui.page_header(
        "Deviation Management",
        "Choose the deviation you want to investigate and click \"Select for "
        "Investigation Workflow\", or record a new one in the Create tab.",
        step=1,
    )

    database.init_db()
    database.seed_sample_deviations()
    _sync_selected_record_from_db()

    _render_active_selection_banner()

    all_records = database.get_all_deviations()

    tab_records, tab_create, tab_edit = st.tabs(
        ["Deviation Records", "Create Deviation", "Edit Deviation"]
    )

    with tab_records:
        _render_records_tab(has_any_records=bool(all_records))

    with tab_create:
        _render_create_tab()

    with tab_edit:
        _render_edit_tab(all_records)


render_deviation_management_page()
ui.step_nav(1)
ui.footer()
