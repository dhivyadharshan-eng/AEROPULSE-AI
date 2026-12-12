import streamlit as st

# ==========================================================
# APPLICATION CONFIGURATION
# ==========================================================

st.set_page_config(
    page_title="AEROPULSE AI | Environmental Intelligence",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==========================================================
# SIDEBAR BRANDING
# ==========================================================

with st.sidebar:
    st.success("CUSTOM NAVIGATION ACTIVE")
    st.markdown(
        """
        <div style="padding: 10px 0 18px 0;">
            <div style="
                font-size: 27px;
                font-weight: 800;
                letter-spacing: 1px;
            ">
                🌿 AEROPULSE
            </div>
            <div style="
                font-size: 12px;
                opacity: 0.7;
                letter-spacing: 2px;
            ">
                ENVIRONMENTAL INTELLIGENCE
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.caption("Monitor. Understand. Predict.")
    st.divider()

# ==========================================================
# 1. OVERVIEW
# ==========================================================

overview = [
    st.Page(
        "pages/01_Overview.py",
        title="Overview",
        icon="🏠",
        default=True,
    )
]

# ==========================================================
# 2. LIVE AIR QUALITY
# ==========================================================

live_air_quality = [
    st.Page(
        "pages/02_Live_Air_Quality.py",
        title="Live Air Quality",
        icon="🌍",
    )
]

# ==========================================================
# 3. ANALYTICS
# ==========================================================

analytics = [
    st.Page(
        "pages/04_Exploratory_Analysis.py",
        title="Analytics",
        icon="📊",
    )
]

# ==========================================================
# 4. AI INTELLIGENCE
# ==========================================================

ai_intelligence = [
    st.Page(
        "pages/05_AI_Prediction.py",
        title="AI Predictions",
        icon="🤖",
    ),
    st.Page(
        "pages/10_AQI_Classification.py",
        title="AQI Classification",
        icon="🌡️",
    ),
    st.Page(
        "pages/06_Anomaly_Detection.py",
        title="Anomaly Detection",
        icon="🚨",
    ),
    st.Page(
        "pages/11_Anomaly_Alert_Center.py",
        title="Alert Center",
        icon="🔔",
    ),
    st.Page(
        "pages/12_Temporal_Spike_Detection.py",
        title="Temporal Spike Detection",
        icon="📈",
    ),
]

# ==========================================================
# 5. REPORTS
# ==========================================================

reports = [
    st.Page(
        "pages/13_Reports.py",
        title="Reports",
        icon="📑",
    )
]

# ==========================================================
# CENTRALIZED NAVIGATION
# ==========================================================

navigation = st.navigation(
    {
        "OVERVIEW": overview,
        "LIVE AIR QUALITY": live_air_quality,
        "ANALYTICS": analytics,
        "AI INTELLIGENCE": ai_intelligence,
        "REPORTS": reports,
    },
    position="sidebar",
    expanded=True,
)

navigation.run()
