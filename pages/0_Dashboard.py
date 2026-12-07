"""Home page for DeviationAssist AI: start or continue an investigation, plus statistics."""

import base64
import html
from pathlib import Path

import pandas as pd
import streamlit as st
from services.database import DEVIATION_STATUSES, get_all_deviations, seed_sample_deviations
from services import charts, mascot, ui

# Inline SVG is stripped by st.html's sanitiser, so the icon goes in as an <img> data URI.
_CHART_ICON = (
    '<img alt="" src="data:image/svg+xml;base64,'
    + base64.b64encode(
        (Path(__file__).resolve().parent.parent / "assets" / "icon_bar_chart.svg").read_bytes()
    ).decode()
    + '">'
)

st.set_page_config(
    page_title="Home — DeviationAssist AI",
    layout="wide",
    page_icon=ui.PAGE_ICON,
)
ui.apply_theme()
mascot.apply_css()
ui.page_header(
    "Welcome to DeviationAssist AI",
    "Investigate pharmaceutical manufacturing deviations step by step: record what "
    "happened, review AI-assisted findings, find the root cause with 5 Whys, and plan "
    "CAPA. The AI suggests; you review and decide.",
)
mascot.slot("wave")

seed_sample_deviations()

deviations = get_all_deviations()

# ---------------------------------------------------------------- Get started
start_col, continue_col = st.columns(2)

with start_col, ui.card("home_start"):
    st.subheader("Start a new investigation", anchor=False)
    st.write(
        "Record a deviation that happened during manufacturing, or pick one "
        "that is already recorded."
    )
    if st.button("Record or select a deviation →", type="primary", key="home_start_btn"):
        st.switch_page(ui.WORKFLOW[0].page)

with continue_col, ui.card("home_continue"):
    st.subheader("Continue where you left off", anchor=False)
    active = ui.active_deviation()
    if active:
        st.html(
            f'<div class="da-home-active"><b>[{html.escape(str(active.get("id")))}] '
            f'{html.escape(str(active.get("title") or "Untitled deviation"))}</b>'
            f'<div class="da-side-badges">{ui.severity_badge(active.get("severity"))} '
            f'{ui.status_badge(active.get("status"))}</div></div>'
            + ui.progress_html(active.get("id"))
        )
        upcoming = ui.next_step(active.get("id"))
        if st.button(f"Continue: {upcoming.name} →", key="home_continue_btn"):
            st.switch_page(upcoming.page)
    else:
        st.write(
            "No investigation in progress yet. Start one, or open a deviation "
            "from the list below."
        )

# ---------------------------------------------------------------- How it works
_STEP_HINTS = (
    "Record what happened, where, and the immediate action taken.",
    "AI drafts a summary, possible contributing factors, and questions. You review them.",
    "Ask \"why\" step by step to reach a cause you can act on.",
    "Draft corrective and preventive actions from your findings.",
    "Save and export the investigation report as PDF.",
)
st.subheader("How it works", anchor=False)
st.html(
    '<div class="da-how">'
    + "".join(
        f'<div class="da-how-step"><span class="da-how-num">{step.number}</span>'
        f"<b>{step.name}</b><p>{hint}</p></div>"
        for step, hint in zip(ui.WORKFLOW, _STEP_HINTS)
    )
    + "</div>"
)

# ---------------------------------------------------------------- Deviation list
st.subheader("Your deviations", anchor=False)
st.caption("Select a row to open that investigation at its next step.")
if deviations:
    rows = [
        {
            "ID": d["id"],
            "Title": d["title"],
            "Severity": d["severity"],
            "Status": d["status"],
            "Progress": sum(ui.step_progress(d["id"])),
        }
        for d in deviations
    ]
    table = st.dataframe(
        rows,
        hide_index=True,
        width="stretch",
        on_select="rerun",
        selection_mode="single-row",
        key="home_deviation_table",
        column_config={
            "ID": st.column_config.NumberColumn(width="small"),
            "Progress": st.column_config.ProgressColumn(
                "Progress", min_value=0, max_value=len(ui.WORKFLOW),
                format=f"%d of {len(ui.WORKFLOW)} steps",
            ),
        },
    )
    picked = table.selection.rows
    if picked:
        record = deviations[picked[0]]
        upcoming = ui.next_step(record["id"])
        if st.button(
            f"Open [{record['id']}] {record['title']}: continue at {upcoming.name} →",
            type="primary",
            key="home_open_btn",
        ):
            ui.set_active_deviation(record)
            st.switch_page(upcoming.page)
else:
    st.info("No deviations recorded yet. Use **Start a new investigation** above.")

st.divider()

# ---------------------------------------------------------------- Statistics
total_deviations = len(deviations)
open_count = sum(1 for d in deviations if d["status"] == "Open")
investigation_count = sum(
    1 for d in deviations if d["status"] == "Under Investigation"
)
closed_count = sum(1 for d in deviations if d["status"] == "Closed")
st.html(
    f'<div class="da-section-title">{_CHART_ICON}<h3>Deviation Overview</h3></div>'
)

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Deviations", total_deviations)
col2.metric("Open", open_count)
col3.metric("Under Investigation", investigation_count)
col4.metric("Closed", closed_count)

st.divider()

status_counts: dict[str, int] = {}
category_counts: dict[str, int] = {}
for d in deviations:
    status_counts[d["status"]] = status_counts.get(d["status"], 0) + 1
    category_counts[d["category"]] = category_counts.get(d["category"], 0) + 1


def _chart_card(key: str, title: str, counts: dict[str, int], category_title: str, order=None) -> None:
    with ui.card(key):
        st.subheader(title, anchor=False)
        if not counts:
            st.info("No deviation data available yet.")
            return
        st.altair_chart(
            charts.count_bar_chart(counts, category_title=category_title, order=order),
            theme=None,
            width="stretch",
        )
        with st.expander("View as table"):
            rows = list(order or counts)
            st.dataframe(
                pd.DataFrame(
                    {category_title: rows, "Deviations": [counts.get(r, 0) for r in rows]}
                ),
                hide_index=True,
                width="stretch",
            )


left, right = st.columns(2)
with left:
    _chart_card(
        "chart_status", "Deviation Status", status_counts, "Status",
        order=[s for s in DEVIATION_STATUSES],
    )
with right:
    _chart_card(
        "chart_categories", "Deviation Categories", category_counts, "Category",
        order=sorted(category_counts, key=lambda c: (-category_counts[c], c)),
    )

ui.footer()
