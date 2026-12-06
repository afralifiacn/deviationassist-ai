
"""Dashboard (home) page for DeviationAssist AI: deviation statistics and quick access."""

import streamlit as st
from services.database import get_all_deviations, seed_sample_deviations
from services import ui

st.set_page_config(
    page_title="Dashboard — DeviationAssist AI",
    layout="wide",
)
ui.apply_theme()
ui.page_header(
    "Dashboard",
    "DeviationAssist AI helps pharmaceutical QA teams document manufacturing "
    "deviations and run a structured preliminary investigation: AI-assisted "
    "findings, 5 Whys root cause analysis, and CAPA suggestions, all reviewed by you.",
)

seed_sample_deviations()

deviations = get_all_deviations()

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

st.divider()

st.subheader("Quick Access")

col1, col2, col3 = st.columns(3)

with col1:
    st.page_link(
        "pages/1_Deviation_Management.py",
        label="Manage Deviations",
        icon="📋"
    )

with col2:
    st.page_link(
        "pages/2_AI_Investigation.py",
        label="AI Investigation",
        icon="🤖"
    )

with col3:
    st.page_link(
        "pages/3_Root_Cause_Analysis.py",
        label="Root Cause Analysis",
        icon="🔍"
    )

ui.footer()
