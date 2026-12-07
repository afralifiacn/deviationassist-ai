"""DeviationAssist AI entry point: registers the pages, draws the sidebar, runs the chosen page.

Start the app with ``streamlit run app.py``.

The sidebar lists places (Home, All Deviations, Reports). The investigation
steps are reached through the progress bar and Back / Continue buttons on each
step page (see services/ui.py), so the app reads as one guided flow.
"""

import streamlit as st

from services import mascot, ui

st.set_page_config(
    page_title="DeviationAssist AI",
    layout="wide",
    page_icon=ui.PAGE_ICON,
)

home = st.Page(
    ui.HOME_PAGE, title="Home", icon=":material/home:", url_path="home", default=True
)
steps = [
    st.Page(step.page, title=step.name, url_path=step.name.replace(" ", "_"))
    for step in ui.WORKFLOW
]
navigation = st.navigation([home, *steps], position="hidden")

ui.apply_theme()
with st.sidebar:
    st.html(
        '<div class="da-tagline">AI-assisted deviation investigation for '
        "pharmaceutical quality teams</div>"
    )
    st.page_link(home, label="Home", icon=":material/home:")
    st.page_link(steps[0], label="All Deviations", icon=":material/folder_open:")
    st.page_link(steps[-1], label="Reports", icon=":material/description:")
    mascot.voice_toggle()
    mascot.apply_voice()

navigation.run()
# After the page runs, so a deviation selected on this interaction shows immediately.
ui.sidebar_context()
