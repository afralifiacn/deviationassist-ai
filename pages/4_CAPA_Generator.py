"""CAPA Generator page for DeviationAssist AI.

Allows users to select a deviation record, inspect reviewed AI Investigation
and preliminary RCA (5 Whys) findings, generate preliminary Corrective and
Preventive Action (CAPA) suggestions via ``services/ai_service.py``, edit/add/
remove draft items, and save human-reviewed CAPA recommendations under the
status ``Preliminary — Pending QA Review``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import streamlit as st

from services import ai_service
from services import database as shared_database
from services import ui

PRELIMINARY_STATUS = "Preliminary — Pending QA Review"

# Temporary in-memory sample deviations used only when services/database.py
# has not yet implemented deviation retrieval (same records as AI Investigation
# and Root Cause Analysis).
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


# ---------------------------------------------------------------------------
# Data loading & cross-feature context helpers
# ---------------------------------------------------------------------------


def _load_deviations() -> tuple[list[dict[str, Any]], str]:
    """Load deviations from shared database if available, else session/sample."""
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


def _get_investigation_findings(dev_key: str) -> dict[str, Any] | None:
    """Return human-reviewed AI Investigation findings for this deviation, if any."""
    store = st.session_state.get("ai_investigation_results") or {}
    reviewed = (store.get(dev_key) or {}).get("reviewed_findings") or {}
    if not isinstance(reviewed, dict) or not reviewed.get("reviewed_by_user"):
        return None

    cleaned = {
        field: str(reviewed.get(field) or "").strip()
        for field in (
            "summary",
            "contributing_factors",
            "investigation_questions",
            "investigator_notes",
        )
        if str(reviewed.get(field) or "").strip()
    }
    if not cleaned:
        return None
    cleaned["reviewed_by_user"] = True
    if reviewed.get("reviewed_at"):
        cleaned["reviewed_at"] = reviewed["reviewed_at"]
    return cleaned


def _get_rca_findings(dev_key: str) -> dict[str, Any] | None:
    """Return saved preliminary RCA (5 Whys) findings for this deviation, if any."""
    store = st.session_state.get("rca_results") or {}
    saved = (store.get(dev_key) or {}).get("saved")
    if isinstance(saved, dict) and saved:
        return saved

    for reader_name in ("get_rca_result", "get_rca_by_deviation"):
        reader = getattr(shared_database, reader_name, None)
        if callable(reader):
            record = reader(dev_key)
            if isinstance(record, dict) and record:
                return record
    return None


# ---------------------------------------------------------------------------
# State & draft helpers
# ---------------------------------------------------------------------------


def _next_item_id(draft: dict[str, Any]) -> int:
    """Allocate a monotonically increasing draft item ID for stable widget keys."""
    item_id = int(draft.get("next_item_id", 1))
    draft["next_item_id"] = item_id + 1
    return item_id


def _new_draft_item(draft: dict[str, Any], action: str = "", target: str = "") -> dict[str, Any]:
    """Create a new editable CAPA draft item with a unique ID."""
    return {
        "id": _next_item_id(draft),
        "action": action,
        "target": target,
    }


def _ensure_capa_entry(dev_key: str) -> dict[str, Any]:
    """Initialize and return the per-deviation CAPA state container.

    Keeps raw ``ai_suggestions`` strictly separate from ``draft`` and ``saved``.
    """
    store = st.session_state.setdefault("capa_results", {})
    if dev_key not in store:
        draft: dict[str, Any] = {
            "corrective_actions": [],
            "preventive_actions": [],
            "next_item_id": 1,
            "review_notes": "",
        }
        draft["corrective_actions"].append(_new_draft_item(draft))
        draft["preventive_actions"].append(_new_draft_item(draft))
        store[dev_key] = {
            "ai_suggestions": None,
            "feedback": None,
            "draft": draft,
            "saved": None,
            "copy_notice": None,
        }
    return store[dev_key]


def _item_widget_keys(dev_key: str, prefix: str, item_id: int) -> tuple[str, str]:
    """Return widget keys (action_key, target_key) for one draft CAPA row."""
    return (
        f"capa_{prefix}_action_{dev_key}_{item_id}",
        f"capa_{prefix}_target_{dev_key}_{item_id}",
    )


def _init_widget(key: str, value: str) -> None:
    """Seed a widget's session value the first time it is rendered."""
    if key not in st.session_state:
        st.session_state[key] = value


def _clear_section_widget_keys(
    dev_key: str, prefix: str, items: list[dict[str, Any]]
) -> None:
    """Remove widget state entries for draft items that are replaced or deleted."""
    for item in items:
        action_key, target_key = _item_widget_keys(dev_key, prefix, int(item["id"]))
        st.session_state.pop(action_key, None)
        st.session_state.pop(target_key, None)


def _collect_valid_actions(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    """Return numbered non-empty actions and whether any row has target without action."""
    cleaned: list[dict[str, Any]] = []
    has_orphan_target = False
    for item in items:
        action = str(item.get("action") or "").strip()
        target = str(item.get("target") or "").strip()
        if action:
            cleaned.append(
                {
                    "step": len(cleaned) + 1,
                    "action": action,
                    "target": target,
                }
            )
        elif target:
            has_orphan_target = True
    return cleaned, has_orphan_target


def _build_saved_record(
    dev_key: str,
    corrective_actions: list[dict[str, Any]],
    preventive_actions: list[dict[str, Any]],
    review_notes: str,
    investigation_findings: dict[str, Any] | None,
    rca_findings: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build the user-reviewed CAPA record shared with downstream features.

    Status always stays ``Preliminary — Pending QA Review`` and ``is_approved``
    is always ``False`` per PRD and AI_RULES safety requirements.
    """
    return {
        "deviation_id": dev_key,
        "corrective_actions": corrective_actions,
        "preventive_actions": preventive_actions,
        "review_notes": review_notes.strip(),
        "status": PRELIMINARY_STATUS,
        "is_approved": False,
        "reviewed_by_user": True,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "used_investigation_findings": bool(investigation_findings),
        "used_rca_findings": bool(rca_findings),
    }


def _persist_to_database(record: dict[str, Any]) -> bool:
    """Save through the shared database service if it exposes a CAPA saver."""
    saver = getattr(shared_database, "save_capa_result", None)
    if callable(saver):
        saver(record)
        return True
    return False


# ---------------------------------------------------------------------------
# Callbacks (run before script rerun)
# ---------------------------------------------------------------------------


def _add_draft_action(dev_key: str, section: str) -> None:
    """Append a blank editable CAPA item to corrective or preventive actions."""
    entry = st.session_state["capa_results"][dev_key]
    draft = entry["draft"]
    draft[section].append(_new_draft_item(draft))


def _delete_draft_action(dev_key: str, section: str, prefix: str, item_id: int) -> None:
    """Remove a draft CAPA item and clean up its widget state keys."""
    entry = st.session_state["capa_results"][dev_key]
    items = entry["draft"][section]
    removed = [item for item in items if int(item["id"]) == item_id]
    entry["draft"][section] = [item for item in items if int(item["id"]) != item_id]
    _clear_section_widget_keys(dev_key, prefix, removed)


def _copy_ai_to_draft(dev_key: str) -> None:
    """Copy raw AI CAPA suggestions into the editable draft sections."""
    entry = st.session_state["capa_results"][dev_key]
    ai_res = entry.get("ai_suggestions")
    if not ai_res or not ai_res.get("success"):
        return

    data = ai_res.get("data") or {}
    draft = entry["draft"]

    _clear_section_widget_keys(dev_key, "ca", draft["corrective_actions"])
    _clear_section_widget_keys(dev_key, "pa", draft["preventive_actions"])

    draft["corrective_actions"] = [
        _new_draft_item(
            draft,
            action=str(item.get("action") or "").strip(),
            target=str(item.get("target") or "").strip(),
        )
        for item in (data.get("corrective_actions") or [])
        if str(item.get("action") or "").strip()
    ]
    draft["preventive_actions"] = [
        _new_draft_item(
            draft,
            action=str(item.get("action") or "").strip(),
            target=str(item.get("target") or "").strip(),
        )
        for item in (data.get("preventive_actions") or [])
        if str(item.get("action") or "").strip()
    ]
    entry["copy_notice"] = (
        "Copied raw AI CAPA suggestions into the editable review draft below."
    )


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _render_result_notices(result: dict[str, Any] | None) -> None:
    """Display API errors, insufficient-information notes, and warnings cleanly."""
    if not result:
        return
    if not result.get("success"):
        st.error(result.get("error") or "AI request failed.")
    if result.get("insufficient_info") and result.get("missing_info_notes"):
        notes = "\n".join(f"- {note}" for note in result["missing_info_notes"])
        st.warning(f"**Insufficient Information Noted:**\n{notes}")
    for warning in result.get("warnings") or []:
        st.warning(warning)


def _render_incident_details(deviation: dict[str, Any], dev_key: str) -> None:
    """Render structured incident metadata and description."""
    with st.expander("Incident Details", expanded=False):
        col1, col2, col3 = st.columns(3)
        col1.markdown(f"**Deviation ID:** `{dev_key}`")
        col1.markdown(
            f"**Date:** {deviation.get('deviation_date') or deviation.get('date') or 'Not provided'}"
        )
        col2.markdown(f"**Category:** {deviation.get('category') or 'Not provided'}")
        col2.markdown(f"**Severity:** {ui.severity_badge(deviation.get('severity'))}", unsafe_allow_html=True)
        col3.markdown(f"**Status:** {ui.status_badge(deviation.get('status'))}", unsafe_allow_html=True)
        col3.markdown(
            "**Area / Equipment:** "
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


def _render_workflow_context(
    investigation_findings: dict[str, Any] | None,
    rca_findings: dict[str, Any] | None,
) -> None:
    """Display available AI Investigation and RCA context used as CAPA input."""
    with st.expander(
        "Investigation & RCA Context Used for CAPA Generation",
        expanded=False,
    ):
        col_inv, col_rca = st.columns(2)
        with col_inv:
            st.markdown("**Reviewed AI Investigation Findings**")
            if not investigation_findings:
                st.caption(
                    "Not saved yet on the AI Investigation page. CAPA suggestions "
                    "can still be generated, but reviewing investigation findings first "
                    "improves relevance."
                )
            else:
                for label, field in (
                    ("Incident Summary", "summary"),
                    ("Potential Contributing Factors", "contributing_factors"),
                    ("Investigator Notes", "investigator_notes"),
                ):
                    value = str(investigation_findings.get(field) or "").strip()
                    if value:
                        st.markdown(f"*{label}:*")
                        st.text(value)

        with col_rca:
            st.markdown("**Preliminary RCA (5 Whys) Findings**")
            if not rca_findings:
                st.caption(
                    "No saved 5 Whys analysis found for this deviation yet. Complete "
                    "Root Cause Analysis first when possible."
                )
            else:
                st.caption(f"RCA Status: {rca_findings.get('status', PRELIMINARY_STATUS)}")
                if rca_findings.get("problem_statement"):
                    st.markdown(
                        f"**Problem Statement:** {rca_findings['problem_statement']}"
                    )
                for why in rca_findings.get("whys") or []:
                    st.markdown(
                        f"- **Why {why.get('step', '?')}:** {why.get('answer', '')}"
                    )
                proposed = str(rca_findings.get("proposed_root_cause") or "").strip()
                if proposed:
                    st.markdown(
                        f"**Proposed Root Cause (Preliminary):** {proposed}"
                    )


def _render_raw_ai_capa(entry: dict[str, Any]) -> None:
    """Render untouched AI CAPA suggestions separated clearly into Corrective and Preventive."""
    st.subheader("Raw AI CAPA Suggestions (Preliminary — Unapproved Recommendations)")
    st.caption(
        "Outputs below come directly from `services/ai_service.py` and remain "
        "separate from your reviewed/edited CAPA draft."
    )

    _render_result_notices(entry.get("feedback"))
    res = entry.get("ai_suggestions")
    if not res or not res.get("success"):
        if not entry.get("feedback"):
            st.write(
                "No AI CAPA suggestions generated yet. Click **Generate CAPA Suggestions** "
                "above or create items manually in the draft below."
            )
        return

    data = res.get("data") or {}
    st.caption(
        "Status: AI-Generated Recommendation Only (Unverified / Not QA-Approved)"
    )

    col_corr, col_prev = st.columns(2)
    with col_corr:
        with ui.card("ai_corrective"):
            st.markdown("### Corrective Actions (Immediate Issue)")
            st.caption("Suggested actions to correct the immediate problem.")
            corrective = data.get("corrective_actions") or []
            if not corrective:
                st.write("No corrective actions suggested.")
            for idx, item in enumerate(corrective, start=1):
                st.markdown(f"**{idx}. {item.get('action', '')}**")
                if item.get("target"):
                    st.caption(f"Target: {item['target']}")

    with col_prev:
        with ui.card("ai_preventive"):
            st.markdown("### Preventive Actions (Recurrence Prevention)")
            st.caption("Suggested actions to prevent systemic recurrence.")
            preventive = data.get("preventive_actions") or []
            if not preventive:
                st.write("No preventive actions suggested.")
            for idx, item in enumerate(preventive, start=1):
                st.markdown(f"**{idx}. {item.get('action', '')}**")
                if item.get("target"):
                    st.caption(f"Target: {item['target']}")

    st.caption(res["meta"]["disclaimer"])


def _render_action_editor_section(
    *,
    dev_key: str,
    title: str,
    subtitle: str,
    section: str,
    prefix: str,
    action_label: str,
    target_label: str,
    action_placeholder: str,
    target_placeholder: str,
    add_button_label: str,
    draft: dict[str, Any],
) -> None:
    """Render an editable list of CAPA items with add and delete controls."""
    st.markdown(f"### {title}")
    st.caption(subtitle)

    items = draft[section]
    if not items:
        st.info(f"No {title.lower()} in draft yet. Click **{add_button_label}** to add one.")

    for idx, item in enumerate(items, start=1):
        item_id = int(item["id"])
        action_key, target_key = _item_widget_keys(dev_key, prefix, item_id)
        _init_widget(action_key, str(item.get("action") or ""))
        _init_widget(target_key, str(item.get("target") or ""))

        with ui.card(f"{prefix}_{item_id}"):
            hdr_col, btn_col = st.columns([5, 1])
            hdr_col.markdown(f"**{action_label} #{idx}**")
            btn_col.button(
                "Remove",
                key=f"capa_{prefix}_del_{dev_key}_{item_id}",
                on_click=_delete_draft_action,
                args=(dev_key, section, prefix, item_id),
                use_container_width=True,
            )
            item["action"] = st.text_area(
                "Action description",
                key=action_key,
                height=80,
                placeholder=action_placeholder,
            )
            item["target"] = st.text_input(
                target_label,
                key=target_key,
                placeholder=target_placeholder,
            )

    st.button(
        add_button_label,
        key=f"capa_{prefix}_add_{dev_key}",
        on_click=_add_draft_action,
        args=(dev_key, section),
    )


def _render_review_and_save_section(
    entry: dict[str, Any],
    dev_key: str,
    investigation_findings: dict[str, Any] | None,
    rca_findings: dict[str, Any] | None,
) -> None:
    """Render the editable human-review CAPA draft, confirmation, and save workflow."""
    st.subheader("Human Review & Editable CAPA Draft")
    st.info(
        "**Temporary Storage Notice:** Persistent CAPA storage is not yet "
        "implemented in `services/database.py`. Reviewed CAPA recommendations are "
        "saved in Streamlit session state (`st.session_state['capa_results']`) "
        "for this session only."
    )

    ai_res = entry.get("ai_suggestions")
    has_ai = bool(ai_res and ai_res.get("success"))

    st.button(
        "Copy Raw AI Suggestions into Draft",
        key=f"capa_copy_ai_{dev_key}",
        disabled=not has_ai,
        on_click=_copy_ai_to_draft,
        args=(dev_key,),
    )
    if entry.get("copy_notice"):
        st.success(entry["copy_notice"])
        entry["copy_notice"] = None

    draft = entry["draft"]

    _render_action_editor_section(
        dev_key=dev_key,
        title="Corrective Actions (User-Reviewed Draft)",
        subtitle="Actions addressing the immediate deviation or nonconformance.",
        section="corrective_actions",
        prefix="ca",
        action_label="Corrective Action",
        target_label="Target / Issue Addressed (optional)",
        action_placeholder="Describe the corrective action to resolve the immediate issue...",
        target_placeholder="e.g., Tablet Coater #2 inlet sensor calibration",
        add_button_label="+ Add Corrective Action",
        draft=draft,
    )

    st.divider()

    _render_action_editor_section(
        dev_key=dev_key,
        title="Preventive Actions (User-Reviewed Draft)",
        subtitle="Systemic actions to prevent the same or similar deviations from recurring.",
        section="preventive_actions",
        prefix="pa",
        action_label="Preventive Action",
        target_label="Target / System or Process Risk Addressed (optional)",
        action_placeholder="Describe the preventive action to avoid recurrence...",
        target_placeholder="e.g., Preventive maintenance schedule & alarm escalation SOP",
        add_button_label="+ Add Preventive Action",
        draft=draft,
    )

    notes_key = f"capa_notes_{dev_key}"
    _init_widget(notes_key, str(draft.get("review_notes") or ""))
    draft["review_notes"] = st.text_area(
        "QA Reviewer Notes / Implementation Considerations (Optional)",
        key=notes_key,
        height=90,
        placeholder="Add owner considerations, verification needs, or dependencies for formal QA review...",
    )

    st.divider()
    st.subheader("Review Confirmation & Save")
    st.warning(
        "Saved CAPA items remain **Preliminary — Pending QA Review** recommendations. "
        "They are **not** officially approved CAPA plans and do not guarantee GMP compliance."
    )

    confirmed = st.checkbox(
        "I have reviewed these CAPA recommendations against actual investigation and RCA "
        "findings and understand they are preliminary suggestions requiring formal QA approval.",
        key=f"capa_confirm_{dev_key}",
    )

    if st.button("Save CAPA (Session)", key=f"capa_save_{dev_key}", type="primary"):
        corrective, orphan_ca = _collect_valid_actions(draft["corrective_actions"])
        preventive, orphan_pa = _collect_valid_actions(draft["preventive_actions"])

        if not confirmed:
            st.warning(
                "Please check the human-review confirmation box before saving "
                "CAPA recommendations."
            )
        elif orphan_ca or orphan_pa:
            st.warning(
                "One or more draft items have a target without an action description. "
                "Enter the action description or remove the incomplete row."
            )
        elif not corrective and not preventive:
            st.warning(
                "Enter or copy at least one Corrective or Preventive Action before saving."
            )
        else:
            record = _build_saved_record(
                dev_key=dev_key,
                corrective_actions=corrective,
                preventive_actions=preventive,
                review_notes=draft["review_notes"],
                investigation_findings=investigation_findings,
                rca_findings=rca_findings,
            )
            entry["saved"] = record
            try:
                in_db = _persist_to_database(record)
            except Exception as exc:  # noqa: BLE001 - keep session save on DB failure
                in_db = False
                st.error(f"Saving to the shared database failed: {exc}")

            st.success(
                "Preliminary CAPA recommendations saved"
                + (" to the shared database." if in_db else " to session state.")
                + " Raw AI suggestions remain preserved separately."
            )


def _render_saved_summary(entry: dict[str, Any]) -> None:
    """Render the last saved human-reviewed CAPA summary."""
    saved = entry.get("saved")
    if not saved:
        return

    st.divider()
    st.subheader("Saved Preliminary CAPA")
    st.caption(f"Status: **{saved['status']}** · Last saved: {saved['saved_at']}")

    col_corr, col_prev = st.columns(2)
    with col_corr:
        st.markdown("**Corrective Actions:**")
        if not saved["corrective_actions"]:
            st.write("_None recorded._")
        for item in saved["corrective_actions"]:
            st.markdown(f"{item['step']}. {item['action']}")
            if item.get("target"):
                st.caption(f"Target: {item['target']}")

    with col_prev:
        st.markdown("**Preventive Actions:**")
        if not saved["preventive_actions"]:
            st.write("_None recorded._")
        for item in saved["preventive_actions"]:
            st.markdown(f"{item['step']}. {item['action']}")
            if item.get("target"):
                st.caption(f"Target: {item['target']}")

    if saved.get("review_notes"):
        st.markdown(f"**Reviewer Notes:** {saved['review_notes']}")


def render_capa_generator_page() -> None:
    """Render the CAPA Generator workflow page."""
    st.set_page_config(page_title="CAPA Generator — DeviationAssist AI", layout="wide")
    ui.apply_theme()
    ui.page_header(
        "CAPA Generator",
        "Turn investigation and root cause findings into corrective and preventive "
        "actions, reviewed and owned by your team.",
        step=4,
    )
    st.warning(
        "**Preliminary Decision-Support Only:** "
        f"{ai_service.STANDARD_DISCLAIMER}"
    )

    deviations, source_mode = _load_deviations()
    if source_mode == "sample":
        st.info(
            "Shared database records are not available yet (`services/database.py` "
            "provides no deviation reader). Displaying built-in sample deviations for "
            "CAPA testing."
        )
    elif source_mode == "session":
        st.info("Loaded deviation records from current session state.")

    if not deviations:
        st.warning("No deviation records available. Create one in Deviation Management first.")
        return

    keys = [_deviation_key(dev, idx) for idx, dev in enumerate(deviations)]
    labels = {
        key: _format_deviation_label(dev, idx)
        for idx, (key, dev) in enumerate(zip(keys, deviations))
    }

    preselected_id = st.session_state.get("selected_deviation_id")
    default_index = keys.index(str(preselected_id)) if str(preselected_id) in keys else 0

    selected_key = st.selectbox(
        "Select Deviation Record",
        options=keys,
        index=default_index,
        format_func=lambda k: labels[k],
        key="capa_deviation_selector",
    )
    selected_deviation = deviations[keys.index(selected_key)]

    st.session_state["selected_deviation_id"] = selected_key
    st.session_state["selected_deviation_record"] = selected_deviation

    _render_incident_details(selected_deviation, selected_key)

    investigation_findings = _get_investigation_findings(selected_key)
    rca_findings = _get_rca_findings(selected_key)
    _render_workflow_context(investigation_findings, rca_findings)

    entry = _ensure_capa_entry(selected_key)

    st.divider()
    st.subheader("Generate Preliminary AI CAPA Suggestions")
    if not investigation_findings and not rca_findings:
        st.info(
            "Neither reviewed AI Investigation findings nor saved RCA (5 Whys) "
            "findings were found for this deviation. Suggestions will be based on "
            "the deviation record alone."
        )

    if st.button(
        "Generate CAPA Suggestions",
        key=f"capa_generate_btn_{selected_key}",
        type="primary",
    ):
        with st.spinner("Generating preliminary corrective and preventive actions..."):
            result = ai_service.generate_capa_suggestions(
                selected_deviation,
                investigation_findings=investigation_findings,
                rca_findings=rca_findings,
            )
        entry["feedback"] = result
        if result["success"]:
            entry["ai_suggestions"] = result

    _render_raw_ai_capa(entry)
    st.divider()
    _render_review_and_save_section(
        entry,
        selected_key,
        investigation_findings,
        rca_findings,
    )
    _render_saved_summary(entry)


render_capa_generator_page()
ui.footer()
