"""Home page for DeviationAssist AI: start or continue an investigation, plus statistics."""

import html

import streamlit as st
from services.database import get_all_deviations, seed_sample_deviations
from services import ui

st.set_page_config(
    page_title="Home — DeviationAssist AI",
    layout="wide",
)
ui.apply_theme()
ui.page_header(
    "Welcome to DeviationAssist AI",
    "Investigate pharmaceutical manufacturing deviations step by step: record what "
    "happened, review AI-assisted findings, find the root cause with 5 Whys, and plan "
    "CAPA. The AI suggests; you review and decide.",
)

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
st.subheader("Deviation Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Deviations", total_deviations)
col2.metric("Open", open_count)
col3.metric("Under Investigation", investigation_count)
col4.metric("Closed", closed_count)

st.divider()

left, right = st.columns(2)

with left:
    st.subheader("Deviation Status")

    status_counts = {}
    for d in deviations:
        status = d["status"]
        status_counts[status] = status_counts.get(status, 0) + 1

    if status_counts:
        st.bar_chart(status_counts)
    else:
        st.info("No deviation data available yet.")

with right:
    st.subheader("Deviation Categories")

    category_counts = {}
    for d in deviations:
        category = d["category"]
        category_counts[category] = category_counts.get(category, 0) + 1

    if category_counts:
        st.bar_chart(category_counts)
    else:
        st.info("No deviation data available yet.")

ui.footer()
