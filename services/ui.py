"""Shared visual components for DeviationAssist AI pages.

Usage in a page::

    from services import ui

    st.set_page_config(...)
    ui.apply_theme()
    ui.page_header("Page Title", "One-line description.", step=2)
    ...
    with ui.card("card_unique_key"):
        ...
    ui.footer()

Colours come from .streamlit/config.toml; this module adds the layout pieces
the theme cannot express (header banner, cards, badges, footer).
"""

from __future__ import annotations

import html
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import streamlit as st

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
_STYLESHEET = _ASSETS_DIR / "styles.css"
_LOGO = _ASSETS_DIR / "logo.svg"
_LOGO_ICON = _ASSETS_DIR / "logo_icon.svg"

WORKFLOW_STEPS: tuple[str, ...] = (
    "Record Deviation",
    "AI Investigation",
    "Root Cause",
    "CAPA",
    "Report",
)

_SEVERITY_TONES: dict[str, str] = {
    "critical": "red",
    "major": "orange",
    "minor": "green",
}

_STATUS_TONES: dict[str, str] = {
    "open": "blue",
    "under investigation": "violet",
    "pending capa": "orange",
    "closed": "gray",
}


def apply_theme() -> None:
    """Inject the shared stylesheet and sidebar logo. Call right after set_page_config."""
    st.html(f"<style>{_STYLESHEET.read_text(encoding='utf-8')}</style>")
    st.logo(str(_LOGO), icon_image=str(_LOGO_ICON), size="large")


def page_header(title: str, subtitle: str | None = None, *, step: int | None = None) -> None:
    """Render the gradient page banner.

    ``title`` is rendered with ``st.title`` so page tests that read ``at.title`` keep working.
    ``step`` (1-based) highlights the page's position in the deviation workflow.
    """
    with st.container(key="page_header"):
        st.html(f'<div class="da-eyebrow">DeviationAssist AI{_step_label(step)}</div>')
        st.title(title, anchor=False)
        if subtitle:
            st.html(f'<p class="da-subtitle">{html.escape(subtitle)}</p>')
        if step is not None:
            st.html(_workflow_chips(step))


@contextmanager
def card(key: str) -> Iterator[None]:
    """A white, softly shadowed section. ``key`` must be unique on the page."""
    with st.container(border=True, key=f"card_{key}"):
        yield


def badge(text: str | None, tone: str = "gray") -> str:
    """Return an HTML pill. Render with ``st.markdown(..., unsafe_allow_html=True)``."""
    label = html.escape(str(text)) if text else "Not provided"
    return f'<span class="da-badge da-badge--{tone}">{label}</span>'


def severity_badge(severity: str | None) -> str:
    return badge(severity, _SEVERITY_TONES.get(str(severity or "").lower(), "gray"))


def status_badge(status: str | None) -> str:
    return badge(status, _STATUS_TONES.get(str(status or "").lower(), "gray"))


def sidebar_context() -> None:
    """Sidebar box showing the deviation currently selected for the workflow.

    (The tagline above the menu is drawn by assets/styles.css.)

    Pages store the selection in ``st.session_state["selected_deviation_record"]``.
    """
    record = st.session_state.get("selected_deviation_record")
    with st.sidebar:
        with st.container(key="active_deviation"):
            st.html('<div class="da-side-label">Active deviation</div>')
            if record:
                title = html.escape(str(record.get("title") or "Untitled deviation"))
                st.html(
                    f'<div class="da-side-title">[{html.escape(str(record.get("id", "?")))}] '
                    f"{title}</div>"
                    f'<div class="da-side-badges">{severity_badge(record.get("severity"))} '
                    f"{status_badge(record.get('status'))}</div>"
                )
            else:
                st.html(
                    '<div class="da-side-empty">None selected yet. Start in '
                    "<b>Deviation Management</b> and choose a record.</div>"
                )


def footer() -> None:
    st.html(
        '<div class="da-footer">DeviationAssist AI · Educational decision-support '
        "prototype · AI output must be reviewed by qualified personnel</div>"
    )


def _step_label(step: int | None) -> str:
    if step is None:
        return ""
    return f" · Step {step} of {len(WORKFLOW_STEPS)}"


def _workflow_chips(current: int) -> str:
    chips = []
    for number, name in enumerate(WORKFLOW_STEPS, start=1):
        state = "is-current" if number == current else ("is-done" if number < current else "")
        chips.append(
            f'<span class="da-step {state}"><b>{number}</b>{html.escape(name)}</span>'
        )
    return '<div class="da-steps">' + '<span class="da-step-sep">›</span>'.join(chips) + "</div>"
