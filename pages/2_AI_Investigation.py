"""AI Investigation page for DeviationAssist AI.

Allows investigators to select a deviation record, generate preliminary AI-assisted
incident summaries, potential contributing factors, investigation questions, and
follow-up questions via services/ai_service.py, and review/edit findings before
passing them to downstream workflow steps.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import streamlit as st

from services import ai_service
from services import database as shared_database
from services import mascot
from services import ui

# Temporary in-memory sample deviations used only when services/database.py
# has not yet implemented deviation retrieval.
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
    },
]


def _load_deviations() -> tuple[list[dict[str, Any]], str]:
    """Load deviations from shared database if implemented, else session/sample fallback.

    Returns (deviations, source_mode) where source_mode is 'database', 'session',
    or 'sample'. Does not invent or duplicate persistent database logic.
    """
    for reader_name in ("get_all_deviations", "get_deviations", "list_deviations"):
        reader = getattr(shared_database, reader_name, None)
        if callable(reader):
            records = reader()
            if isinstance(records, list):
                return [r for r in records if isinstance(r, dict)], "database"

    session_records = st.session_state.get("deviations")
    if isinstance(session_records, list) and session_records:
        return [r for r in session_records if isinstance(r, dict)], "session"

    return SAMPLE_DEVIATIONS, "sample"


def _deviation_key(deviation: dict[str, Any], index: int) -> str:
    """Return a stable string key for a deviation record."""
    raw_id = deviation.get("id")
    if raw_id is not None and str(raw_id).strip():
        return str(raw_id).strip()
    return f"idx-{index}"


def _format_deviation_label(deviation: dict[str, Any], index: int) -> str:
    """Format a readable label for the deviation selectbox."""
    dev_id = _deviation_key(deviation, index)
    title = str(deviation.get("title") or "Untitled Deviation").strip()
    severity = str(deviation.get("severity") or "").strip()
    return f"[{dev_id}] {title} ({severity})" if severity else f"[{dev_id}] {title}"


def _ensure_investigation_entry(dev_key: str) -> dict[str, Any]:
    """Initialize and return the per-deviation investigation state container.

    Keeps raw `ai_suggestions` strictly separate from `reviewed_findings`.
    """
    store = st.session_state.setdefault("ai_investigation_results", {})
    if dev_key not in store:
        store[dev_key] = {
            "ai_suggestions": {
                "summary": None,
                "contributing_factors": None,
                "investigation_questions": None,
                "followup_questions": None,
            },
            "feedback": {
                "summary": None,
                "contributing_factors": None,
                "investigation_questions": None,
                "followup_questions": None,
            },
            "reviewed_findings": {
                "summary": "",
                "contributing_factors": "",
                "investigation_questions": "",
                "investigator_notes": "",
                "reviewed_by_user": False,
                "reviewed_at": None,
            },
        }
    return store[dev_key]


def _format_summary_text(summary_result: dict[str, Any] | None) -> str:
    """Convert raw AI summary payload into editable plain text."""
    if not summary_result or not summary_result.get("success"):
        return ""
    data = summary_result.get("data") or {}
    summary = str(data.get("summary") or "").strip()
    facts = data.get("key_facts_observed") or []
    lines = [summary] if summary else []
    if facts:
        lines.append("")
        lines.append("Key Facts Observed:")
        lines.extend(f"- {fact}" for fact in facts)
    return "\n".join(lines).strip()


def _format_factors_text(factors_result: dict[str, Any] | None) -> str:
    """Convert raw AI contributing factors payload into editable plain text."""
    if not factors_result or not factors_result.get("success"):
        return ""
    items = (factors_result.get("data") or {}).get("potential_contributing_factors") or []
    lines: list[str] = []
    for item in items:
        category = item.get("category") or "General"
        factor = item.get("factor") or ""
        basis = item.get("basis_in_input") or ""
        line = f"[{category}] {factor}"
        if basis:
            line += f" (Basis: {basis})"
        lines.append(f"- {line}")
    return "\n".join(lines)


def _format_questions_text(questions_result: dict[str, Any] | None) -> str:
    """Convert raw AI investigation questions payload into editable plain text."""
    if not questions_result or not questions_result.get("success"):
        return ""
    items = (questions_result.get("data") or {}).get("investigation_questions") or []
    lines: list[str] = []
    for idx, item in enumerate(items, start=1):
        question = item.get("question") or ""
        rationale = item.get("rationale") or ""
        entry = f"{idx}. {question}"
        if rationale:
            entry += f" — Rationale: {rationale}"
        lines.append(entry)
    return "\n".join(lines)


def _render_result_notices(result: dict[str, Any] | None) -> None:
    """Display errors, insufficient-information notes, and warnings cleanly."""
    if not result:
        return
    if not result.get("success"):
        st.error(result.get("error") or "AI request failed.")
    if result.get("insufficient_info") and result.get("missing_info_notes"):
        notes = "\n".join(f"- {n}" for n in result["missing_info_notes"])
        st.warning(f"**Insufficient Information Noted:**\n{notes}")
    for warning in result.get("warnings") or []:
        st.warning(warning)


def _render_incident_details(deviation: dict[str, Any], dev_key: str) -> None:
    """Render structured incident metadata and description."""
    st.subheader("Incident Details")
    col1, col2, col3 = st.columns(3)
    col1.markdown(f"**Deviation ID:** `{dev_key}`")
    col1.markdown(
        f"**Date:** {deviation.get('deviation_date') or deviation.get('date') or 'Not provided'}"
    )
    col2.markdown(f"**Category:** {deviation.get('category') or 'Not provided'}")
    col2.markdown(f"**Severity:** {ui.severity_badge(deviation.get('severity'))}", unsafe_allow_html=True)
    col3.markdown(f"**Status:** {ui.status_badge(deviation.get('status'))}", unsafe_allow_html=True)
    col3.markdown(
        f"**Area / Equipment:** "
        f"{deviation.get('area_or_equipment') or deviation.get('equipment') or 'Not provided'}"
    )

    if deviation.get("product_or_batch"):
        st.markdown(f"**Product / Batch:** {deviation['product_or_batch']}")
    if deviation.get("immediate_action") or deviation.get("immediate_action_taken"):
        action = deviation.get("immediate_action") or deviation.get(
            "immediate_action_taken"
        )
        st.markdown(f"**Immediate Action Taken:** {action}")

    st.markdown("**Description:**")
    st.info(str(deviation.get("description") or "No description provided."))


def _render_raw_ai_section(entry: dict[str, Any]) -> None:
    """Display untouched AI suggestions labeled clearly as preliminary."""
    st.subheader("Raw AI Suggestions (Preliminary — Requires Human Review)")
    st.caption(
        "These outputs come directly from the shared AI service (`services/ai_service.py`) "
        "and remain separate from your edited/reviewed findings below."
    )

    suggestions = entry["ai_suggestions"]
    feedback = entry["feedback"]

    # 1. Summary display
    with st.expander("1. AI Incident Summary (Preliminary Suggestion)", expanded=True):
        _render_result_notices(feedback.get("summary"))
        res = suggestions.get("summary")
        if res and res.get("success"):
            data = res["data"]
            st.caption("Status: AI-Generated Suggestion (Unverified)")
            st.write(data.get("summary", ""))
            facts = data.get("key_facts_observed") or []
            if facts:
                st.markdown("**Key Facts Observed in Input:**")
                for fact in facts:
                    st.markdown(f"- {fact}")
            st.caption(res["meta"]["disclaimer"])
        elif not feedback.get("summary"):
            st.write("No AI incident summary generated yet.")

    # 2. Contributing factors display
    with st.expander(
        "2. Potential Contributing Factors (Hypotheses Only — Not Confirmed Root Causes)",
        expanded=True,
    ):
        _render_result_notices(feedback.get("contributing_factors"))
        res = suggestions.get("contributing_factors")
        if res and res.get("success"):
            st.caption("Status: Preliminary AI Hypotheses (Not Confirmed Root Causes)")
            factors = (res["data"] or {}).get("potential_contributing_factors") or []
            for item in factors:
                st.markdown(
                    f"- **[{item.get('category', 'General')}]** {item.get('factor', '')}"
                )
                if item.get("basis_in_input"):
                    st.caption(f"Basis in provided text: {item['basis_in_input']}")
            st.caption(res["meta"]["disclaimer"])
        elif not feedback.get("contributing_factors"):
            st.write("No potential contributing factors generated yet.")

    # 3. Investigation questions display
    with st.expander("3. Suggested Investigation Questions (Preliminary)", expanded=True):
        _render_result_notices(feedback.get("investigation_questions"))
        res = suggestions.get("investigation_questions")
        if res and res.get("success"):
            st.caption("Status: AI-Generated Investigation Prompts (Unverified)")
            questions = (res["data"] or {}).get("investigation_questions") or []
            for idx, item in enumerate(questions, start=1):
                st.markdown(f"**{idx}. {item.get('question', '')}**")
                if item.get("rationale"):
                    st.caption(f"Rationale: {item['rationale']}")
            st.caption(res["meta"]["disclaimer"])
        elif not feedback.get("investigation_questions"):
            st.write("No investigation questions generated yet.")

    # 4. Follow-up questions display
    with st.expander("4. AI-Assisted Follow-Up Questions (Preliminary)", expanded=False):
        _render_result_notices(feedback.get("followup_questions"))
        res = suggestions.get("followup_questions")
        if res and res.get("success"):
            st.caption("Status: AI-Generated Follow-Up Prompts (Unverified)")
            questions = (res["data"] or {}).get("followup_questions") or []
            for idx, item in enumerate(questions, start=1):
                st.markdown(f"**{idx}. {item.get('question', '')}**")
                if item.get("purpose"):
                    st.caption(f"Purpose: {item['purpose']}")
            st.caption(res["meta"]["disclaimer"])
        elif not feedback.get("followup_questions"):
            st.write("No follow-up questions generated yet.")


def _render_human_review_section(entry: dict[str, Any], dev_key: str) -> None:
    """Render editable review fields and save user-verified findings separately."""
    st.subheader("Human Review & Verified Investigation Findings")
    st.info(
        "**Temporary Storage Notice:** Persistent investigation storage is not yet "
        "implemented in `services/database.py`. Reviewed findings are saved in "
        "Streamlit session state (`st.session_state['ai_investigation_results']`) "
        "for this session only."
    )

    suggestions = entry["ai_suggestions"]
    reviewed = entry["reviewed_findings"]

    summary_widget_key = f"review_summary_{dev_key}"
    factors_widget_key = f"review_factors_{dev_key}"
    questions_widget_key = f"review_questions_{dev_key}"
    notes_widget_key = f"review_notes_{dev_key}"
    confirm_widget_key = f"review_confirm_{dev_key}"

    # Initialize widget state from saved reviewed findings if not yet populated
    if summary_widget_key not in st.session_state:
        st.session_state[summary_widget_key] = reviewed.get("summary", "")
    if factors_widget_key not in st.session_state:
        st.session_state[factors_widget_key] = reviewed.get("contributing_factors", "")
    if questions_widget_key not in st.session_state:
        st.session_state[questions_widget_key] = reviewed.get(
            "investigation_questions", ""
        )
    if notes_widget_key not in st.session_state:
        st.session_state[notes_widget_key] = reviewed.get("investigator_notes", "")

    has_any_ai = any(
        isinstance(suggestions.get(k), dict) and suggestions[k].get("success")
        for k in ("summary", "contributing_factors", "investigation_questions")
    )

    if st.button(
        "Copy Raw AI Suggestions into Review Draft",
        key=f"copy_ai_draft_{dev_key}",
        disabled=not has_any_ai,
    ):
        if suggestions["summary"] and suggestions["summary"].get("success"):
            st.session_state[summary_widget_key] = _format_summary_text(
                suggestions["summary"]
            )
        if suggestions["contributing_factors"] and suggestions[
            "contributing_factors"
        ].get("success"):
            st.session_state[factors_widget_key] = _format_factors_text(
                suggestions["contributing_factors"]
            )
        if suggestions["investigation_questions"] and suggestions[
            "investigation_questions"
        ].get("success"):
            st.session_state[questions_widget_key] = _format_questions_text(
                suggestions["investigation_questions"]
            )
        st.success("Copied raw AI suggestions into the editable review draft below.")

    edited_summary = st.text_area(
        "Reviewed Incident Summary (User-Edited)",
        key=summary_widget_key,
        height=130,
    )
    edited_factors = st.text_area(
        "Reviewed Potential Contributing Factors (User-Edited)",
        key=factors_widget_key,
        height=130,
    )
    edited_questions = st.text_area(
        "Reviewed Investigation Questions & Plan (User-Edited)",
        key=questions_widget_key,
        height=130,
    )
    edited_notes = st.text_area(
        "Additional Investigator Notes / Evidence Observed",
        key=notes_widget_key,
        height=100,
    )

    confirmed = st.checkbox(
        "I have reviewed these outputs against actual incident facts and understand "
        "AI suggestions do not constitute confirmed root causes or QA approval.",
        key=confirm_widget_key,
        value=bool(reviewed.get("reviewed_by_user", False)),
    )

    if st.button("Save Reviewed Findings (Session)", key=f"save_review_{dev_key}"):
        if not confirmed:
            st.warning(
                "Please check the human-review confirmation box before saving "
                "reviewed investigation findings."
            )
        elif not any(
            [
                edited_summary.strip(),
                edited_factors.strip(),
                edited_questions.strip(),
                edited_notes.strip(),
            ]
        ):
            st.warning("Enter or copy at least one finding before saving.")
        else:
            reviewed["summary"] = edited_summary.strip()
            reviewed["contributing_factors"] = edited_factors.strip()
            reviewed["investigation_questions"] = edited_questions.strip()
            reviewed["investigator_notes"] = edited_notes.strip()
            reviewed["reviewed_by_user"] = True
            reviewed["reviewed_at"] = datetime.now(timezone.utc).isoformat()
            st.success(
                "Reviewed investigation findings saved to session state. "
                "Raw AI suggestions remain preserved separately."
            )

    if reviewed.get("reviewed_by_user"):
        st.success(
            f"Human-reviewed findings recorded for `{dev_key}` "
            f"(last saved: {reviewed.get('reviewed_at')})."
        )


def render_ai_investigation_page() -> None:
    """Render the AI Investigation workflow page."""
    st.set_page_config(
        page_title="AI Investigation — DeviationAssist AI",
        layout="wide",
        page_icon=ui.PAGE_ICON,
    )
    ui.apply_theme()
    mascot.apply_css()
    ui.page_header(
        "AI-Assisted Deviation Investigation",
        "Generate AI suggestions for this deviation, review and edit them, then "
        "confirm and save your reviewed findings.",
        step=2,
    )
    st.warning(
        "**Preliminary Decision-Support Only:** "
        f"{ai_service.STANDARD_DISCLAIMER}"
    )

    deviations, source_mode = _load_deviations()
    if source_mode == "sample":
        st.info(
            "Shared database records are not available yet (`services/database.py` "
            "is currently empty). Displaying built-in sample deviations for "
            "investigation testing."
        )
    elif source_mode == "session":
        st.info(
            "Loaded deviation records from current session state. Persistent "
            "database storage is pending `services/database.py`."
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

    selected_key = ui.deviation_switcher(
        keys, labels, default_index, key="ai_inv_deviation_selector"
    )
    selected_deviation = deviations[keys.index(selected_key)]

    st.session_state["selected_deviation_id"] = selected_key
    st.session_state["selected_deviation_record"] = selected_deviation

    with ui.card("incident_details"):
        _render_incident_details(selected_deviation, selected_key)
    st.divider()

    entry = _ensure_investigation_entry(selected_key)

    st.subheader("Generate Preliminary AI Investigation Assistance")
    mascot_slot = mascot.slot()
    additional_context = st.text_input(
        "Optional Additional Context for Contributing Factors",
        key=f"additional_context_{selected_key}",
        placeholder="e.g., Sensor calibration log, operator shift notes...",
    )
    focus_area = st.text_input(
        "Optional Focus Area for Investigation Questions",
        key=f"focus_area_{selected_key}",
        placeholder="e.g., Equipment calibration, SOP compliance, material handling...",
    )

    btn_col1, btn_col2, btn_col3 = st.columns(3)

    if btn_col1.button(
        "Generate Incident Summary",
        key=f"btn_summary_{selected_key}",
        use_container_width=True,
    ):
        mascot.show(mascot_slot, "thinking")
        with st.spinner("Generating preliminary incident summary..."):
            result = ai_service.generate_incident_summary(selected_deviation)
        mascot.show(mascot_slot, mascot.state_for(result))
        entry["feedback"]["summary"] = result
        if result["success"]:
            entry["ai_suggestions"]["summary"] = result

    if btn_col2.button(
        "Generate Contributing Factors",
        key=f"btn_factors_{selected_key}",
        use_container_width=True,
    ):
        mascot.show(mascot_slot, "thinking")
        with st.spinner("Generating potential contributing factors..."):
            result = ai_service.generate_contributing_factors(
                selected_deviation,
                additional_context=additional_context or None,
            )
        mascot.show(mascot_slot, mascot.state_for(result))
        entry["feedback"]["contributing_factors"] = result
        if result["success"]:
            entry["ai_suggestions"]["contributing_factors"] = result

    if btn_col3.button(
        "Generate Investigation Questions",
        key=f"btn_questions_{selected_key}",
        use_container_width=True,
    ):
        factors_arg: list[str] | None = None
        raw_factors_res = entry["ai_suggestions"].get("contributing_factors")
        if raw_factors_res and raw_factors_res.get("success"):
            factors_arg = [
                item.get("factor", "")
                for item in (raw_factors_res.get("data") or {}).get(
                    "potential_contributing_factors", []
                )
                if item.get("factor")
            ]
        mascot.show(mascot_slot, "thinking")
        with st.spinner("Generating suggested investigation questions..."):
            result = ai_service.generate_investigation_questions(
                selected_deviation,
                contributing_factors=factors_arg,
                focus_area=focus_area or None,
            )
        mascot.show(mascot_slot, mascot.state_for(result))
        entry["feedback"]["investigation_questions"] = result
        if result["success"]:
            entry["ai_suggestions"]["investigation_questions"] = result

    with st.expander("Optional: Generate AI-Assisted Follow-Up Questions", expanded=False):
        followup_context = st.text_area(
            "Current Investigation Findings or Notes",
            key=f"followup_context_{selected_key}",
            placeholder="Enter an observation, interview answer, or gap to explore further...",
            height=80,
        )
        if st.button("Generate Follow-Up Questions", key=f"btn_followup_{selected_key}"):
            mascot.show(mascot_slot, "thinking")
            with st.spinner("Generating follow-up questions..."):
                result = ai_service.generate_followup_questions(
                    selected_deviation,
                    context=followup_context,
                    purpose="investigation",
                    max_questions=3,
                )
            mascot.show(mascot_slot, mascot.state_for(result))
            entry["feedback"]["followup_questions"] = result
            if result["success"]:
                entry["ai_suggestions"]["followup_questions"] = result

    st.divider()
    _render_raw_ai_section(entry)
    st.divider()
    _render_human_review_section(entry, selected_key)


render_ai_investigation_page()
ui.step_nav(2)
ui.footer()
