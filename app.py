"""DeviationAssist AI entry point: defines sidebar navigation and runs the chosen page.

Start the app with ``streamlit run app.py``. Page content lives in pages/;
add a new page by adding an ``st.Page`` entry below.
"""

import streamlit as st

from services import ui

st.set_page_config(page_title="DeviationAssist AI", layout="wide")

navigation = st.navigation(
    {
        "": [
            st.Page(
                "pages/0_Dashboard.py",
                title="Dashboard",
                icon=":material/space_dashboard:",
                url_path="dashboard",
                default=True,
            ),
        ],
        "Investigation workflow": [
            st.Page(
                "pages/1_Deviation_Management.py",
                title="1 · Deviation Management",
                icon=":material/assignment_add:",
                url_path="Deviation_Management",
            ),
            st.Page(
                "pages/2_AI_Investigation.py",
                title="2 · AI Investigation",
                icon=":material/manage_search:",
                url_path="AI_Investigation",
            ),
            st.Page(
                "pages/3_Root_Cause_Analysis.py",
                title="3 · Root Cause Analysis",
                icon=":material/account_tree:",
                url_path="Root_Cause_Analysis",
            ),
            st.Page(
                "pages/4_CAPA_Generator.py",
                title="4 · CAPA Generator",
                icon=":material/build_circle:",
                url_path="CAPA_Generator",
            ),
        ],
        "Output": [
            st.Page(
                "pages/5_Report_Management.py",
                title="Report Management",
                icon=":material/description:",
                url_path="Report_Management",
            ),
        ],
    }
)

ui.apply_theme()
navigation.run()
# After the page runs, so a deviation selected on this interaction shows immediately.
ui.sidebar_context()
