"""Deon, the DeviationAssist AI mascot.

A small animated helper for AI-powered pages. It has five states:

- ``idle``      closed mouth, blinks now and then
- ``thinking``  head tilts, dots bounce (use while waiting for the AI)
- ``talking``   mouth moves for about five seconds, then closes
- ``error``     confused face (use when the AI call failed)
- ``wave``      full-body greeting for the Home page: waves a few times, then
                holds still; clicking Deon makes him wave again

Everything is CSS, so there is no JavaScript and no extra dependency. Usage::

    from services import mascot

    mascot.apply_css()                      # once per page run, after ui.apply_theme()
    slot = mascot.slot()                    # draws Deon (idle) where you call it

    mascot.show(slot, "thinking")
    with st.spinner("..."):
        result = ai_service.generate_incident_summary(deviation)
    mascot.show(slot, mascot.state_for(result))

Home page usage::

    mascot.apply_css()
    mascot.slot("wave")

Voice (optional): app.py draws a "Deon's voice" switch in the sidebar with
``mascot.voice_toggle()`` and installs the speech script once with
``mascot.apply_voice()``. The voice is off by default. With it on, Deon speaks his
bubble line when the AI starts thinking, answers, or fails, and whenever he is
clicked. It uses the browser's built-in speech, so nothing is sent anywhere, and
it needs Streamlit 1.52+ (older versions simply stay silent).

Deon only ever presents suggestions as preliminary; edit ``MESSAGES`` to change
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
_SPRITE_FILE = _ASSET_DIR / "deon_sprite.webp"
_ERROR_FILE = _ASSET_DIR / "deon_error.webp"
_WAVE_FILE = _ASSET_DIR / "deon_wave.webp"
_VOICE_FILE = _ASSET_DIR / "voice.js"

MESSAGES: dict[str, str] = {
    "idle": "Hi, I'm Deon! Pick a deviation, then ask me for a preliminary suggestion.",
    "thinking": "Let me think about this",
    "talking": (
        "Here's a preliminary suggestion. "
        "Please review and verify it before using it."
    ),
    "error": "Oops, I couldn't get a suggestion this time. Check the message below.",
    "wave": (
        "Hi, I'm Deon, your DeviationAssist AI helper! Start a new investigation "
        "below, or continue where you left off. Click me to say hi again."
    ),
}
STATES: tuple[str, ...] = tuple(MESSAGES)

# What Deon says out loud when it differs from the bubble text.
SPOKEN: dict[str, str] = {
    "wave": (
        "Hi, I'm Deon, your DeviationAssist AI helper! "
        "Start a new investigation, or continue where you left off."
    ),
}
# States spoken as soon as they appear. The greeting waits for a click instead,
# because browsers do not allow speech before the person has interacted.
AUTO_SPEAK_STATES: tuple[str, ...] = ("thinking", "talking", "error")
VOICE_KEY = "deon_voice"


def _data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


@functools.lru_cache(maxsize=1)
def build_css() -> str:
    """The mascot stylesheet with its images inlined (built once per process)."""
    css = _CSS_FILE.read_text(encoding="utf-8")
    css = css.replace("__MASCOT_SPRITE__", _data_uri(_SPRITE_FILE, "image/webp"))
    css = css.replace("__MASCOT_ERROR__", _data_uri(_ERROR_FILE, "image/webp"))
    return css.replace("__MASCOT_WAVE__", _data_uri(_WAVE_FILE, "image/webp"))


def build_markup(state: str, message: str | None = None, *, voice: bool = False) -> str:
    """HTML for one mascot state. ``message`` replaces the default bubble text.

    ``voice`` says whether Deon may speak; the speech script reads it, together
    with the line to say, from the data-* attributes on the outer element.
    """
    if state not in MESSAGES:
        raise ValueError(f"Unknown mascot state '{state}'. Use one of: {', '.join(STATES)}.")
    text = html.escape(message if message is not None else MESSAGES[state])
    spoken = message if message is not None else SPOKEN.get(state, MESSAGES[state])
    data = (
        f'data-state="{state}" data-voice="{"on" if voice else "off"}" '
        f'data-auto="{1 if state in AUTO_SPEAK_STATES else 0}" '
        f'data-say="{html.escape(spoken, quote=True)}"'
    )
    if state == "thinking":
        text += '<span class="da-dots"><span>.</span><span>.</span><span>.</span></span>'
    if state == "wave":
        # A hidden checkbox plus its label: each click flips the checkbox, which
        # switches the CSS animation name and so restarts the wave (no JavaScript).
        return (
            f'<div class="da-mascot da-mascot--wave" {data}>'
            '<input type="checkbox" id="da-wave-toggle" class="da-wave-toggle" '
            'aria-label="Make Deon wave again">'
            '<label class="da-mascot-fig" for="da-wave-toggle" title="Click to make Deon wave">'
            '<span class="da-wave-stage" role="img" '
            'aria-label="Deon, the DeviationAssist AI mascot, waving">'
            '<span class="da-wave-body"></span><span class="da-wave-arcs"></span>'
            "</span></label>"
            f'<div class="da-mascot-bubble">{text}</div>'
            "</div>"
        )
    return (
        f'<div class="da-mascot da-mascot--{state}" {data} role="img" '
        'aria-label="Deon, the DeviationAssist AI mascot">'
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


def voice_enabled() -> bool:
    """Whether the person switched Deon's voice on (off by default)."""
    try:
        return bool(st.session_state.get(VOICE_KEY, False))
    except Exception:  # no session, e.g. markup built outside a running app
        return False


def voice_toggle() -> bool:
    """The "Deon's voice" switch. Draw it once per run (app.py puts it in the sidebar)."""
    return st.toggle(
        "Deon's voice",
        key=VOICE_KEY,
        value=False,
        help="Deon reads his speech bubble aloud with your browser's voice. "
        "Turn it off to keep him quiet.",
    )


@functools.lru_cache(maxsize=1)
def build_voice_js() -> str:
    """The speech script (assets/mascot/voice.js)."""
    return _VOICE_FILE.read_text(encoding="utf-8")


def apply_voice() -> None:
    """Install the speech script once per run. Does nothing on Streamlit < 1.52."""
    try:
        st.html(f"<script>{build_voice_js()}</script>", unsafe_allow_javascript=True)
    except TypeError:
        pass  # this Streamlit cannot run JavaScript in st.html: Deon stays silent


def show(placeholder: Any, state: str, message: str | None = None) -> None:
    """Draw Deon in ``state`` inside ``placeholder`` (an ``st.empty()``)."""
    placeholder.html(build_markup(state, message, voice=voice_enabled()))


def slot(state: str = "idle", message: str | None = None) -> Any:
    """Reserve a spot on the page, draw Deon there, and return the placeholder."""
    placeholder = st.empty()
    show(placeholder, state, message)
    return placeholder
