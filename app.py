"""
AEROPULSE AI
Central Application Entry Point
Clean five-page navigation with shared appearance controls.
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
# GLOBAL APPEARANCE
# ==========================================================

theme, glass = render_theme_controls()
apply_global_styles(theme=theme, glass=glass)


# ==========================================================
# SIDEBAR BRANDING
# ==========================================================

with st.sidebar:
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
# EXACTLY FIVE SIDEBAR NAVIGATION ITEMS
#
# Use a flat list rather than grouped navigation. Grouped
# navigation creates section headings plus child links,
# which made the sidebar appear to contain many tabs.
#
# The existing feature pages and modules are retained in
# the repository. This change only controls the five
# primary entry points shown in the sidebar.
# ==========================================================

pages = [
    st.Page(
        "pages/01_Overview.py",
        title="Overview",
        icon="🏠",
        default=True,
    ),
    st.Page(
        "pages/02_Live_Air_Quality.py",
        title="Live Air Quality",
        icon="🌍",
    ),
    st.Page(
        "pages/04_Exploratory_Analysis.py",
        title="Analytics",
        icon="📊",
    ),
    st.Page(
        "pages/04_AI_Intelligence.py",
        title="AI Intelligence",
        icon="🤖",
    ),
    st.Page(
        "pages/13_Reports.py",
        title="Reports",
        icon="📑",
    ),
]


navigation = st.navigation(
    pages,
    position="sidebar",
)


# ==========================================================
# RUN APPLICATION
# ==========================================================

navigation.run()
