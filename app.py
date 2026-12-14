"""
AEROPULSE AI
Central Application Entry Point
Phase 6A - Five-section Navigation
"""

import streamlit as st

from modules.ui_theme import (
    render_theme_controls,
    apply_global_styles,
)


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
# GLOBAL THEME
# ==========================================================

theme, glass = render_theme_controls()

apply_global_styles(
    theme=theme,
    glass=glass,
)


# ==========================================================
# SIDEBAR BRANDING
# ==========================================================

with st.sidebar:

    st.markdown(
        """
        <div style="padding: 12px 0 18px 0;">

            <div style="
                font-size: 27px;
                font-weight: 800;
                letter-spacing: 1px;
            ">
                🌿 AEROPULSE
            </div>

            <div style="
                font-size: 11px;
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
        title="Overview Dashboard",
        icon="🏠",
        default=True,
    ),

]


# ==========================================================
# 2. LIVE AIR QUALITY
# ==========================================================

live_air_quality = [

    st.Page(
        "pages/02_Live_Air_Quality.py",
        title="Live Monitoring",
        icon="📡",
    ),

    st.Page(
        "pages/02_Real_Air_Quality.py",
        title="Real Air Quality",
        icon="🌍",
    ),

]


# ==========================================================
# 3. ANALYTICS
# ==========================================================

analytics = [

    st.Page(
        "pages/04_Exploratory_Analysis.py",
        title="Exploratory Analysis",
        icon="📊",
    ),

    st.Page(
        "pages/03_Data_Quality.py",
        title="Data Quality",
        icon="🧹",
    ),

    st.Page(
        "pages/08_Geographic_Analysis.py",
        title="Geographic Analysis",
        icon="🗺️",
    ),

    st.Page(
        "pages/07_Database_Diagnostics.py",
        title="Database Diagnostics",
        icon="🗄️",
    ),

    st.Page(
        "pages/09_AI_Data_Preparation.py",
        title="AI Data Preparation",
        icon="⚙️",
    ),

]


# ==========================================================
# 4. AI INTELLIGENCE
# ==========================================================

ai_intelligence = [

    st.Page(
        "pages/04_AI_Intelligence.py",
        title="AI Intelligence Center",
        icon="🤖",
    ),

]


# ==========================================================
# 5. REPORTS
# ==========================================================

reports = [

    st.Page(
        "pages/13_Reports.py",
        title="Reports & Downloads",
        icon="📑",
    ),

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


# ==========================================================
# RUN APPLICATION
# ==========================================================

navigation.run()
