
import streamlit as st

st.set_page_config(
    page_title="DeviationAssist AI",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom styling
st.markdown("""
<style>
    .main-title {
        font-size: 32px;
        font-weight: 700;
        color: #2563EB;
    }
    .subtitle {
        color: #64748B;
        font-size: 15px;
    }
    div[data-testid="stMetric"] {
        background-color: #F8FAFC;
        padding: 18px;
        border-radius: 12px;
        border: 1px solid #E2E8F0;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.title("🧪 DeviationAssist AI")
    st.caption("Pharmaceutical Quality Management")
    st.divider()
    st.markdown("### Navigation")
    st.page_link("app.py", label="Dashboard", icon="🏠")
    st.page_link("pages/1_Deviation_Management.py",
                 label="Deviation Management", icon="📋")
    st.page_link("pages/2_AI_Investigation.py",
                 label="AI Investigation", icon="🤖")
    st.page_link("pages/3_Root_Cause_Analysis.py",
                 label="Root Cause Analysis", icon="🔍")
    st.page_link("pages/4_CAPA_Generator.py",
                 label="CAPA Generator", icon="🛠️")
    st.page_link("pages/5_Report_Management.py",
                 label="Report Management", icon="📄")

# Dashboard
st.markdown('<p class="main-title">Dashboard</p>',
            unsafe_allow_html=True)
st.markdown(
    '<p class="subtitle">Overview of pharmaceutical deviation management</p>',
    unsafe_allow_html=True
)

st.divider()

st.subheader("Deviation Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Deviations", "0")
col2.metric("Open", "0")
col3.metric("Under Investigation", "0")
col4.metric("Closed", "0")

st.divider()

left, right = st.columns(2)

with left:
    st.subheader("Deviation Status")
    st.info("Deviation status statistics will appear here.")

with right:
    st.subheader("Deviation Categories")
    st.info("Deviation category statistics will appear here.")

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
