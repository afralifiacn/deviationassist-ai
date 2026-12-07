"""Kursor kustom (Deon lab robot) untuk DeviationAssist AI.

Streamlit tidak punya fitur kursor bawaan, jadi PNG di assets/cursors/ di-embed
sebagai base64 ke CSS variable lalu di-inject lewat st.markdown.
Panggil inject_cursor() sekali per halaman (di tempat styles.css dimuat).
"""
from __future__ import annotations

import base64
import json
from functools import lru_cache
from pathlib import Path

import streamlit as st

CURSOR_DIR = Path(__file__).resolve().parent.parent / "assets" / "cursors"

FALLBACK = {
    "default": "auto", "pointer": "pointer", "active": "pointer", "text": "text",
    "crosshair": "crosshair", "move": "move", "nwse": "nwse-resize",
    "ew": "ew-resize", "ns": "ns-resize", "not-allowed": "not-allowed",
    "wait": "wait", "progress": "progress", "help": "help",
}
CURSOR_NAMES = tuple(FALLBACK)


@lru_cache(maxsize=1)
def build_css() -> str:
    meta_path = CURSOR_DIR / "cursors.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    variables = []
    for name, fallback in FALLBACK.items():
        png = CURSOR_DIR / f"{name}.png"
        if png.exists() and name in meta:
            b64 = base64.b64encode(png.read_bytes()).decode()
            hx, hy = meta[name]
            variables.append(f'--cur-{name}: url("data:image/png;base64,{b64}") {hx} {hy}, {fallback};')
        else:  # file belum ada -> pakai kursor bawaan browser
            variables.append(f"--cur-{name}: {fallback};")

    return f"""
:root {{ {' '.join(variables)} }}
html, body, .stApp {{ cursor: var(--cur-default) !important; }}
a, button, [role="button"], [role="tab"], [role="option"], summary, select,
label[for], input[type="checkbox"], input[type="radio"], input[type="range"],
[data-baseweb="select"], [data-baseweb="select"] *,
[data-testid="stFileUploaderDropzone"], [data-testid="stSidebarNav"] a
{{ cursor: var(--cur-pointer) !important; }}
a:active, button:active, [role="button"]:active {{ cursor: var(--cur-active) !important; }}
input[type="text"], input[type="number"], input[type="password"], textarea,
[contenteditable="true"] {{ cursor: var(--cur-text) !important; }}
[data-testid="stTooltipIcon"], [data-testid="stTooltipIcon"] * {{ cursor: var(--cur-help) !important; }}
.js-plotly-plot .nsewdrag {{ cursor: var(--cur-crosshair) !important; }}
.stApp[data-teststate="running"] {{ cursor: var(--cur-progress) !important; }}
button:disabled, [disabled], [aria-disabled="true"] {{ cursor: var(--cur-not-allowed) !important; }}
"""


def inject_cursor() -> None:
    st.html(f"<style>{build_css()}</style>")

