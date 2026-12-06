"""Root Cause Analysis (5 Whys) page for DeviationAssist AI.

Guides the user through a preliminary 5 Whys analysis for a selected deviation:
- The user writes each Why question and answer (with optional evidence notes).
- AI-assisted follow-up Why questions come from the shared AI service
  (`ai_service.generate_followup_questions(..., purpose="five_whys")`).
- The user writes the proposed root cause themselves. The page never generates
  or presents a root cause as confirmed; every saved analysis stays
  "Preliminary — Pending QA Review".

Saved RCA results live in `st.session_state["rca_results"][<deviation_id>]["saved"]`
(see `_build_saved_record` for the schema) so CAPA Generator and Report Management
can reuse them. When `services/database.py` provides `save_rca_result`, it is
called as well.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import streamlit as st

from services import ai_service
from services import database as shared_database
from services import ui

MAX_WHYS = 5
PRELIMINARY_STATUS = "Preliminary — Pending QA Review"

# Temporary in-memory sample deviations used only when services/database.py
# has not yet implemented deviation retrieval (same records as AI Investigation).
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
# Data loading
# ---------------------------------------------------------------------------


def _load_deviations() -> tuple[list[dict[str, Any]], str]:
    """Load deviations from the shared database if available, else session/sample."""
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
    raw_id = deviation.get("id")
    if raw_id is not None and str(raw_id).strip():
        return str(raw_id).strip()
    return f"idx-{index}"


def _format_deviation_label(deviation: dict[str, Any], index: int) -> str:
    dev_id = _deviation_key(deviation, index)
    title = str(deviation.get("title") or "Untitled Deviation").strip()
    severity = str(deviation.get("severity") or "").strip()
    return f"[{dev_id}] {title} ({severity})" if severity else f"[{dev_id}] {title}"


def _get_investigation_findings(dev_key: str) -> dict[str, Any] | None:
    """Return human-reviewed AI Investigation findings for this deviation, if saved."""
    store = st.session_state.get("ai_investigation_results") or {}
    reviewed = (store.get(dev_key) or {}).get("reviewed_findings") or {}
    if reviewed.get("reviewed_by_user"):
        return reviewed
    return None


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------


def _default_question(step: int, deviation: dict[str, Any]) -> str:
    if step == 1:
        title = str(deviation.get("title") or "this deviation").strip()
        return f"Why did '{title}' occur?"
    return "Why did that happen?"


def _ensure_rca_entry(dev_key: str, deviation: dict[str, Any]) -> dict[str, Any]:
    """Initialize and return the per-deviation RCA state container.

    `draft` holds what the user is currently editing, `ai_followups` holds raw AI
    responses (kept separate), and `saved` holds the last user-reviewed analysis.
    """
    store = st.session_state.setdefault("rca_results", {})
    if dev_key not in store:
        store[dev_key] = {
            "draft": {
                "problem_statement": str(deviation.get("title") or "").strip(),
                "whys": [
                    {
                        "question": _default_question(step, deviation),
                        "answer": "",
                        "evidence": "",
                    }
                    for step in range(1, MAX_WHYS + 1)
                ],
                "proposed_root_cause": "",
                "notes": "",
            },
            "ai_followups": {},
            "saved": None,
        }
    return store[dev_key]


def _widget_key(dev_key: str, field: str, step: int | None = None) -> str:
    suffix = f"_{step}" if step is not None else ""
    return f"rca_{field}_{dev_key}{suffix}"


def _init_widget(key: str, value: str) -> None:
    """Seed a widget's value from the draft the first time it is rendered."""
    if key not in st.session_state:
        st.session_state[key] = value


def _answered_steps(whys: list[dict[str, str]]) -> list[tuple[int, dict[str, str]]]:
    return [
        (idx, why)
        for idx, why in enumerate(whys, start=1)
        if str(why.get("answer") or "").strip()
    ]


def _find_gaps(whys: list[dict[str, str]]) -> list[int]:
    """Return Why steps left empty while a later step has an answer."""
    answered = [bool(str(w.get("answer") or "").strip()) for w in whys]
    if not any(answered):
        return []
    last = max(i for i, a in enumerate(answered) if a)
    return [i + 1 for i in range(last) if not answered[i]]


def _build_history(whys: list[dict[str, str]], up_to_step: int) -> list[dict[str, str]]:
    """Prior Why Q&A pairs (before `up_to_step`) for the AI follow-up prompt."""
    history: list[dict[str, str]] = []
    for idx in range(1, up_to_step):
        why = whys[idx - 1]
        if str(why.get("answer") or "").strip():
            history.append(
                {
                    "step": f"Why {idx}",
                    "question": str(why.get("question") or "").strip(),
                    "answer": str(why.get("answer") or "").strip(),
                }
            )
    return history


def _build_saved_record(
    dev_key: str,
    draft: dict[str, Any],
    investigation_findings: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build the user-reviewed RCA record shared with downstream features.

    Schema (also usable as `rca_findings` for `ai_service.generate_capa_suggestions`):
        deviation_id, method, problem_statement,
        whys: [{step, question, answer, evidence}],
        proposed_root_cause, notes, status, is_confirmed (always False),
        reviewed_by_user, saved_at, used_investigation_findings
    """
    whys = [
        {
            "step": idx,
            "question": str(why.get("question") or "").strip(),
            "answer": str(why.get("answer") or "").strip(),
            "evidence": str(why.get("evidence") or "").strip(),
        }
        for idx, why in _answered_steps(draft["whys"])
    ]
    return {
        "deviation_id": dev_key,
        "method": "5 Whys",
        "problem_statement": str(draft.get("problem_statement") or "").strip(),
        "whys": whys,
        "proposed_root_cause": str(draft.get("proposed_root_cause") or "").strip(),
        "notes": str(draft.get("notes") or "").strip(),
        "status": PRELIMINARY_STATUS,
        "is_confirmed": False,
        "reviewed_by_user": True,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "used_investigation_findings": bool(investigation_findings),
    }


def _persist_to_database(record: dict[str, Any]) -> bool:
    """Save through the shared database service if it exposes an RCA saver."""
    saver = getattr(shared_database, "save_rca_result", None)
    if callable(saver):
        saver(record)
        return True
    return False


# ---------------------------------------------------------------------------
# Callbacks (run before the script reruns, so they may set widget values)
# ---------------------------------------------------------------------------


def _use_ai_question(dev_key: str, target_step: int, question: str) -> None:
    key = _widget_key(dev_key, "question", target_step)
    st.session_state[key] = question
    st.session_state["rca_results"][dev_key]["draft"]["whys"][target_step - 1][
        "question"
    ] = question


def _copy_last_answer_to_root_cause(dev_key: str, answer: str) -> None:
    st.session_state[_widget_key(dev_key, "root_cause")] = answer
    st.session_state["rca_results"][dev_key]["draft"]["proposed_root_cause"] = answer


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _render_result_notices(result: dict[str, Any] | None) -> None:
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
        st.markdown("**Description:**")
        st.info(str(deviation.get("description") or "No description provided."))


def _render_investigation_reference(findings: dict[str, Any] | None) -> None:
    with st.expander("Reviewed AI Investigation Findings (Reference)", expanded=False):
        if not findings:
            st.write(
                "No reviewed findings saved for this deviation on the AI Investigation "
                "page yet. You can still run the 5 Whys analysis."
            )
            return
        for label, field in (
            ("Incident Summary", "summary"),
            ("Potential Contributing Factors", "contributing_factors"),
            ("Investigator Notes", "investigator_notes"),
        ):
            value = str(findings.get(field) or "").strip()
            if value:
                st.markdown(f"**{label}:**")
                st.text(value)


def _render_followup_suggestions(
    entry: dict[str, Any], dev_key: str, step: int
) -> None:
    result = entry["ai_followups"].get(str(step))
    if not result:
        return
    _render_result_notices(result)
    if not result.get("success"):
        return

    st.caption("AI-suggested follow-up questions (preliminary — review before use)")
    questions = (result.get("data") or {}).get("followup_questions") or []
    for q_idx, item in enumerate(questions):
        question = str(item.get("question") or "").strip()
        col_q, col_btn = st.columns([4, 1])
        col_q.markdown(f"- {question}")
        if item.get("purpose"):
            col_q.caption(f"Purpose: {item['purpose']}")
        if step < MAX_WHYS:
            col_btn.button(
                f"Use as Why {step + 1}",
                key=f"rca_use_q_{dev_key}_{step}_{q_idx}",
                on_click=_use_ai_question,
                args=(dev_key, step + 1, question),
            )
    st.caption(result["meta"]["disclaimer"])


def _render_why_steps(
    entry: dict[str, Any],
    dev_key: str,
    deviation: dict[str, Any],
    investigation_findings: dict[str, Any] | None,
) -> None:
    draft = entry["draft"]
    st.subheader("5 Whys Analysis")
    st.caption(
        "Start from the problem statement and keep asking why. Stop when you reach a "
        "cause that can be addressed by an action — fewer than five steps is fine."
    )

    for step in range(1, MAX_WHYS + 1):
        why = draft["whys"][step - 1]
        q_key = _widget_key(dev_key, "question", step)
        a_key = _widget_key(dev_key, "answer", step)
        e_key = _widget_key(dev_key, "evidence", step)
        _init_widget(q_key, why["question"])
        _init_widget(a_key, why["answer"])
        _init_widget(e_key, why["evidence"])

        with ui.card(f"why_{step}"):
            st.markdown(f"**Why {step}**")
            why["question"] = st.text_input("Question", key=q_key)
            why["answer"] = st.text_area(
                "Answer",
                key=a_key,
                height=80,
                placeholder="Your answer, based on facts gathered in the investigation.",
            )
            why["evidence"] = st.text_input(
                "Supporting evidence (optional)",
                key=e_key,
                placeholder="e.g., calibration log, interview, batch record page.",
            )

            if step < MAX_WHYS:
                has_answer = bool(why["answer"].strip())
                if st.button(
                    f"Suggest follow-up questions for Why {step + 1} (AI)",
                    key=f"rca_ai_btn_{dev_key}_{step}",
                    disabled=not has_answer,
                    help=None if has_answer else "Answer this Why first.",
                ):
                    context: dict[str, Any] = {
                        "problem_statement": draft["problem_statement"],
                        "current_why_step": step,
                        "current_why_question": why["question"],
                        "current_why_answer": why["answer"],
                    }
                    if investigation_findings:
                        context["reviewed_contributing_factors"] = (
                            investigation_findings.get("contributing_factors") or ""
                        )
                    with st.spinner("Generating follow-up Why questions..."):
                        result = ai_service.generate_followup_questions(
                            deviation,
                            context=context,
                            history=_build_history(draft["whys"], step),
                            purpose="five_whys",
                            max_questions=3,
                        )
                    entry["ai_followups"][str(step)] = result

                _render_followup_suggestions(entry, dev_key, step)


def _render_conclusion(entry: dict[str, Any], dev_key: str) -> None:
    draft = entry["draft"]
    st.subheader("Proposed Root Cause (Preliminary)")
    st.warning(
        "Write the proposed root cause yourself, based on the chain above. It is a "
        "preliminary hypothesis only and is **not** a confirmed root cause until "
        "verified by qualified QA personnel through the official procedure."
    )

    answered = _answered_steps(draft["whys"])
    if answered:
        last_step, last_why = answered[-1]
        st.button(
            f"Copy answer from Why {last_step} as starting point",
            key=f"rca_copy_last_{dev_key}",
            on_click=_copy_last_answer_to_root_cause,
            args=(dev_key, last_why["answer"].strip()),
        )

    rc_key = _widget_key(dev_key, "root_cause")
    notes_key = _widget_key(dev_key, "notes")
    _init_widget(rc_key, draft["proposed_root_cause"])
    _init_widget(notes_key, draft["notes"])

    draft["proposed_root_cause"] = st.text_area(
        "Proposed root cause (preliminary hypothesis)", key=rc_key, height=90
    )
    draft["notes"] = st.text_area(
        "Additional notes / verification still needed", key=notes_key, height=90
    )


def _render_save_section(
    entry: dict[str, Any],
    dev_key: str,
    investigation_findings: dict[str, Any] | None,
) -> None:
    draft = entry["draft"]
    st.subheader("Review & Save")
    st.info(
        "**Temporary Storage Notice:** `services/database.py` does not yet provide "
        "RCA storage (`save_rca_result`). Saved analyses are kept in Streamlit session state "
        "(`st.session_state['rca_results']`) for this session only."
    )

    gaps = _find_gaps(draft["whys"])
    if gaps:
        st.warning(
            "Why step(s) "
            + ", ".join(str(g) for g in gaps)
            + " are empty while a later step is answered. Check that the chain is complete."
        )

    confirmed = st.checkbox(
        "I have reviewed this 5 Whys analysis against the actual investigation facts "
        "and understand the proposed root cause is preliminary and not confirmed.",
        key=_widget_key(dev_key, "confirm"),
    )

    if st.button("Save RCA (Session)", key=f"rca_save_{dev_key}", type="primary"):
        if not confirmed:
            st.warning("Please check the review confirmation box before saving.")
        elif not draft["problem_statement"].strip():
            st.warning("Enter a problem statement before saving.")
        elif not _answered_steps(draft["whys"]):
            st.warning("Answer at least Why 1 before saving.")
        else:
            record = _build_saved_record(dev_key, draft, investigation_findings)
            entry["saved"] = record
            try:
                in_db = _persist_to_database(record)
            except Exception as exc:  # noqa: BLE001 - keep session save on DB failure
                in_db = False
                st.error(f"Saving to the shared database failed: {exc}")
            st.success(
                "Preliminary RCA saved"
                + (" to the shared database." if in_db else " to session state.")
            )


def _render_saved_summary(entry: dict[str, Any], dev_key: str) -> None:
    saved = entry.get("saved")
    if not saved:
        return
    st.subheader("Saved Preliminary RCA")
    st.caption(f"Status: **{saved['status']}** · Last saved: {saved['saved_at']}")
    st.markdown(f"**Problem statement:** {saved['problem_statement']}")
    for why in saved["whys"]:
        st.markdown(f"**Why {why['step']}:** {why['question']}")
        st.markdown(f"↳ {why['answer']}")
        if why["evidence"]:
            st.caption(f"Evidence: {why['evidence']}")
    st.markdown(
        "**Proposed root cause (preliminary, not confirmed):** "
        f"{saved['proposed_root_cause'] or '_Not yet stated._'}"
    )
    if saved["notes"]:
        st.markdown(f"**Notes:** {saved['notes']}")


def render_root_cause_analysis_page() -> None:
    """Render the Root Cause Analysis (5 Whys) page."""
    st.set_page_config(page_title="Root Cause Analysis — DeviationAssist AI", layout="wide")
    ui.apply_theme()
    ui.page_header(
        "Root Cause Analysis — 5 Whys",
        "Work from the problem statement to a probable root cause, one \"why\" at a time, "
        "with evidence for each step.",
        step=3,
    )
    st.warning(
        "**Preliminary Decision-Support Only:** "
        f"{ai_service.STANDARD_DISCLAIMER}"
    )

    deviations, source_mode = _load_deviations()
    if source_mode == "sample":
        st.info(
            "Shared database records are not available (`services/database.py` "
            "provides no deviation reader). Displaying built-in sample deviations."
        )
    elif source_mode == "session":
        st.info("Loaded deviation records from current session state.")

    if not deviations:
        st.warning("No deviation records available. Create one in Deviation Management first.")
        return

    keys = [_deviation_key(dev, idx) for idx, dev in enumerate(deviations)]
    labels = {key: _format_deviation_label(dev, idx) for idx, (key, dev) in enumerate(zip(keys, deviations))}

    preselected_id = st.session_state.get("selected_deviation_id")
    default_index = keys.index(str(preselected_id)) if str(preselected_id) in keys else 0

    selected_key = st.selectbox(
        "Select Deviation Record",
        options=keys,
        index=default_index,
        format_func=lambda k: labels[k],
        key="rca_deviation_selector",
    )
    deviation = deviations[keys.index(selected_key)]
    st.session_state["selected_deviation_id"] = selected_key
    st.session_state["selected_deviation_record"] = deviation

    _render_incident_details(deviation, selected_key)
    investigation_findings = _get_investigation_findings(selected_key)
    _render_investigation_reference(investigation_findings)

    entry = _ensure_rca_entry(selected_key, deviation)

    st.divider()
    ps_key = _widget_key(selected_key, "problem")
    _init_widget(ps_key, entry["draft"]["problem_statement"])
    entry["draft"]["problem_statement"] = st.text_area(
        "Problem Statement",
        key=ps_key,
        height=70,
        help="A short, factual statement of what went wrong.",
    )

    _render_why_steps(entry, selected_key, deviation, investigation_findings)
    st.divider()
    _render_conclusion(entry, selected_key)
    st.divider()
    _render_save_section(entry, selected_key, investigation_findings)
    _render_saved_summary(entry, selected_key)


render_root_cause_analysis_page()
ui.footer()
