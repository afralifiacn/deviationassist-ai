"""Shared visual and workflow components for DeviationAssist AI pages.

A workflow step page looks like::

    from services import ui

    st.set_page_config(...)
    ui.apply_theme()
    ui.page_header("Page Title", "What to do on this page.", step=3)
    ...
    selected_key = ui.deviation_switcher(keys, labels, default_index, key="..._selector")
    ...
    # at the very end of the page module:
    ui.step_nav(3)
    ui.footer()

Colours come from .streamlit/config.toml; layout pieces from assets/styles.css.
"""

from __future__ import annotations

import base64
import html
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator

import streamlit as st

from services.cursor import inject_cursor

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
_STYLESHEET = _ASSETS_DIR / "styles.css"
_BACKGROUND = _ASSETS_DIR / "background.svg"
_WATERMARK = _ASSETS_DIR / "watermark.svg"
_LOGO = _ASSETS_DIR / "logo.svg"
_LOGO_ICON = _ASSETS_DIR / "logo_icon.svg"

# Browser-tab favicon: pass as page_icon to every st.set_page_config call.
PAGE_ICON = str(_ASSETS_DIR / "favicon.png")

HOME_PAGE = "pages/0_Dashboard.py"


@dataclass(frozen=True)
class Step:
    number: int
    short: str  # progress-bar chip
    name: str  # buttons and sidebar
    page: str  # page file, as registered in app.py


WORKFLOW: tuple[Step, ...] = (
    Step(1, "Record", "Deviation Management", "pages/1_Deviation_Management.py"),
    Step(2, "Investigate", "AI Investigation", "pages/2_AI_Investigation.py"),
    Step(3, "Root Cause", "Root Cause Analysis", "pages/3_Root_Cause_Analysis.py"),
    Step(4, "CAPA", "CAPA Generator", "pages/4_CAPA_Generator.py"),
    Step(5, "Report", "Report Management", "pages/5_Report_Management.py"),
)

_SEVERITY_TONES: dict[str, str] = {"critical": "red", "major": "orange", "minor": "green"}
_STATUS_TONES: dict[str, str] = {
    "open": "blue",
    "under investigation": "violet",
    "pending capa": "orange",
    "closed": "gray",
}

_STEPPER_SLOT = "_ui_stepper_slot"


# ---------------------------------------------------------------- page frame


def apply_theme() -> None:
    """Inject the shared stylesheet and sidebar logo. Call right after set_page_config."""
    css = _STYLESHEET.read_text(encoding="utf-8")
    for placeholder, svg in (("__BACKGROUND_SVG__", _BACKGROUND), ("__WATERMARK_SVG__", _WATERMARK)):
        encoded = base64.b64encode(svg.read_bytes()).decode("ascii")
        css = css.replace(placeholder, f"data:image/svg+xml;base64,{encoded}")
    st.html(f"<style>{css}</style>")
    inject_cursor()
    st.logo(str(_LOGO), icon_image=str(_LOGO_ICON), size="large")


def page_header(title: str, subtitle: str | None = None, *, step: int | None = None) -> None:
    """Render the gradient page banner.

    ``title`` uses ``st.title`` so page tests that read ``at.title`` keep working.
    With ``step``, the banner reserves room for the clickable progress bar, which
    ``step_nav`` fills in at the end of the page, once this run's saves are known.
    """
    with st.container(key="page_header"):
        eyebrow = "DeviationAssist AI"
        if step is not None:
            eyebrow += f" · Step {step} of {len(WORKFLOW)}"
        st.html(f'<div class="da-eyebrow">{eyebrow}</div>')
        st.title(title, anchor=False)
        if subtitle:
            st.html(f'<p class="da-subtitle">{html.escape(subtitle)}</p>')
        if step is not None:
            st.session_state[_STEPPER_SLOT] = st.container()


@contextmanager
def card(key: str) -> Iterator[None]:
    """A white, softly shadowed section. ``key`` must be unique on the page."""
    with st.container(border=True, key=f"card_{key}"):
        yield


def footer() -> None:
    st.html(
        '<div class="da-footer">DeviationAssist AI · Educational decision-support '
        "prototype · AI output must be reviewed by qualified personnel</div>"
    )


# ---------------------------------------------------------------- badges


def badge(text: str | None, tone: str = "gray") -> str:
    """Return an HTML pill. Render with ``st.markdown(..., unsafe_allow_html=True)``."""
    label = html.escape(str(text)) if text else "Not provided"
    return f'<span class="da-badge da-badge--{tone}">{label}</span>'


def severity_badge(severity: str | None) -> str:
    return badge(severity, _SEVERITY_TONES.get(str(severity or "").lower(), "gray"))


def status_badge(status: str | None) -> str:
    return badge(status, _STATUS_TONES.get(str(status or "").lower(), "gray"))


# ---------------------------------------------------------------- workflow state


def active_deviation() -> dict | None:
    """The deviation selected for the workflow, shared by every page."""
    return st.session_state.get("selected_deviation_record")


def set_active_deviation(record: dict) -> None:
    st.session_state["selected_deviation_id"] = str(record["id"])
    st.session_state["selected_deviation_record"] = record


def step_progress(deviation_id: object) -> list[bool]:
    """Which workflow steps are done for a deviation, in WORKFLOW order.

    Each step page keeps its results in session state, keyed by deviation id.
    A report page can mark step 5 done by storing
    ``st.session_state["report_results"][<id>]["saved"]``.
    """
    if deviation_id is None:
        return [False] * len(WORKFLOW)
    key = str(deviation_id)
    state = st.session_state

    def saved(store_name: str) -> bool:
        return bool(((state.get(store_name) or {}).get(key) or {}).get("saved"))

    investigation = (state.get("ai_investigation_results") or {}).get(key) or {}
    return [
        True,  # the deviation is recorded
        bool((investigation.get("reviewed_findings") or {}).get("reviewed_by_user")),
        saved("rca_results"),
        saved("capa_results"),
        saved("report_results"),
    ]


def next_step(deviation_id: object) -> Step:
    """First step not yet done (the last step when everything is done)."""
    for step, done in zip(WORKFLOW, step_progress(deviation_id)):
        if not done:
            return step
    return WORKFLOW[-1]


# ---------------------------------------------------------------- workflow UI


def deviation_switcher(
    keys: list[str],
    labels: dict[str, str],
    default_index: int,
    *,
    key: str,
    format_func: Callable[[str], str] | None = None,
) -> str:
    """Show which deviation this step works on, with a folded-away selector to switch.

    Replaces a step page's own "Select Deviation Record" selectbox; the selectbox
    (and its key) stays the same, it just lives inside a collapsed expander.
    """
    current = st.session_state.get(key)
    if current not in keys:
        current = keys[default_index]
    with st.expander(f"**Working on:** {labels[current]}  ·  :gray[switch deviation]"):
        return st.selectbox(
            "Select Deviation Record",
            options=keys,
            index=default_index,
            format_func=format_func or (lambda k: labels[k]),
            key=key,
        )


def step_nav(current: int) -> None:
    """Fill the banner's progress bar and add Back / Continue buttons for step ``current``.

    Call at the very end of a step page so the progress reflects this run's saves.
    Nothing is locked: every step can be opened, the next one is highlighted.
    """
    record = active_deviation()
    progress = step_progress(record.get("id") if record else None)

    slot = st.session_state.pop(_STEPPER_SLOT, None)
    if slot is not None:
        with slot, st.container(horizontal=True, gap="small", key="stepper"):
            for step, done in zip(WORKFLOW, progress):
                state = "current" if step.number == current else ("done" if done else "todo")
                mark = "✓" if done and step.number != current else str(step.number)
                if st.button(
                    f"{mark}  {step.short}",
                    key=f"wf_step_{step.number}_{state}",
                    help=f"Step {step.number}: {step.name}",
                    disabled=step.number == current,
                ):
                    st.switch_page(step.page)

    previous = WORKFLOW[current - 2] if current > 1 else None
    following = WORKFLOW[current] if current < len(WORKFLOW) else None
    with st.container(horizontal=True, horizontal_alignment="distribute", key="step_nav"):
        if previous:
            if st.button(f"← Back: {previous.name}", key="step_nav_back"):
                st.switch_page(previous.page)
        else:
            if st.button("← Home", key="step_nav_back"):
                st.switch_page(HOME_PAGE)
        if following:
            if st.button(
                f"Continue to {following.name} →", type="primary", key="step_nav_next"
            ):
                st.switch_page(following.page)


def progress_html(deviation_id: object) -> str:
    """A small segmented progress bar with an 'n of 5 steps done' caption."""
    progress = step_progress(deviation_id)
    segments = "".join(
        f'<span class="da-progress-seg{" is-done" if done else ""}"></span>' for done in progress
    )
    return (
        f'<div class="da-progress">{segments}</div>'
        f'<div class="da-progress-label">{sum(progress)} of {len(progress)} steps done</div>'
    )


def sidebar_context() -> None:
    """Sidebar box for the deviation being investigated, with a Continue button."""
    record = active_deviation()
    with st.sidebar, st.container(key="active_deviation"):
        st.html('<div class="da-side-label">Active investigation</div>')
        if not record:
            st.html(
                '<div class="da-side-empty">None yet. Open <b>All Deviations</b> '
                "to pick a deviation or record a new one.</div>"
            )
            return
        title = html.escape(str(record.get("title") or "Untitled deviation"))
        st.html(
            f'<div class="da-side-title">[{html.escape(str(record.get("id", "?")))}] {title}</div>'
            f'<div class="da-side-badges">{severity_badge(record.get("severity"))} '
            f"{status_badge(record.get('status'))}</div>"
            + progress_html(record.get("id"))
        )
        upcoming = next_step(record.get("id"))
        if st.button(
            f"Continue: {upcoming.name} →",
            key="sidebar_continue",
            type="primary",
            width="stretch",
        ):
            st.switch_page(upcoming.page)
