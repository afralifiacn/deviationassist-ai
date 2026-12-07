"""Devi, the DeviationAssist AI mascot.

A small animated helper for AI-powered pages. It has four states:

- ``idle``      closed mouth, blinks now and then
- ``thinking``  head tilts, dots bounce (use while waiting for the AI)
- ``talking``   mouth moves for about five seconds, then closes
- ``error``     confused face (use when the AI call failed)

Everything is CSS, so there is no JavaScript and no extra dependency. Usage::

    from services import mascot

    mascot.apply_css()                      # once per page run, after ui.apply_theme()
    slot = mascot.slot()                    # draws Devi (idle) where you call it

    mascot.show(slot, "thinking")
    with st.spinner("..."):
        result = ai_service.generate_incident_summary(deviation)
    mascot.show(slot, mascot.state_for(result))

Devi only ever presents suggestions as preliminary; edit ``MESSAGES`` to change
the speech bubble text. Images and CSS live in ``assets/mascot/``.
"""

from __future__ import annotations

import base64
import functools
import html
from pathlib import Path
from typing import Any

import streamlit as st

_ASSET_DIR = Path(__file__).resolve().parent.parent / "assets" / "mascot"
_CSS_FILE = _ASSET_DIR / "mascot.css"
_SPRITE_FILE = _ASSET_DIR / "devi_sprite.webp"
_ERROR_FILE = _ASSET_DIR / "devi_error.webp"

MESSAGES: dict[str, str] = {
    "idle": "Hi, I'm Devi! Pick a deviation, then ask me for a preliminary suggestion.",
    "thinking": "Let me think about this",
    "talking": (
        "Here's a preliminary suggestion. "
        "Please review and verify it before using it."
    ),
    "error": "Oops, I couldn't get a suggestion this time. Check the message below.",
}
STATES: tuple[str, ...] = tuple(MESSAGES)


def _data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


@functools.lru_cache(maxsize=1)
def build_css() -> str:
    """The mascot stylesheet with its images inlined (built once per process)."""
    css = _CSS_FILE.read_text(encoding="utf-8")
    css = css.replace("__MASCOT_SPRITE__", _data_uri(_SPRITE_FILE, "image/webp"))
    return css.replace("__MASCOT_ERROR__", _data_uri(_ERROR_FILE, "image/webp"))


def build_markup(state: str, message: str | None = None) -> str:
    """HTML for one mascot state. ``message`` replaces the default bubble text."""
    if state not in MESSAGES:
        raise ValueError(f"Unknown mascot state '{state}'. Use one of: {', '.join(STATES)}.")
    text = html.escape(message if message is not None else MESSAGES[state])
    if state == "thinking":
        text += '<span class="da-dots"><span>.</span><span>.</span><span>.</span></span>'
    return (
        f'<div class="da-mascot da-mascot--{state}" role="img" '
        'aria-label="Devi, the DeviationAssist AI mascot">'
        '<div class="da-mascot-fig"><div class="da-mascot-sprite"></div></div>'
        f'<div class="da-mascot-bubble">{text}</div>'
        "</div>"
    )


def state_for(result: Any) -> str:
    """``talking`` for a successful ai_service result, ``error`` otherwise."""
    ok = isinstance(result, dict) and bool(result.get("success"))
    return "talking" if ok else "error"


def apply_css() -> None:
    """Inject the mascot stylesheet. Call once per page run."""
    st.html(f"<style>{build_css()}</style>")


def show(placeholder: Any, state: str, message: str | None = None) -> None:
    """Draw Devi in ``state`` inside ``placeholder`` (an ``st.empty()``)."""
    placeholder.html(build_markup(state, message))


def slot(state: str = "idle", message: str | None = None) -> Any:
    """Reserve a spot on the page, draw Devi there, and return the placeholder."""
    placeholder = st.empty()
    show(placeholder, state, message)
    return placeholder
