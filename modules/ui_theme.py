"""
AEROPULSE AI
Phase 6B — Global UI Theme System
"""

import streamlit as st


# ==========================================================
# THEME CONTROLS
# ==========================================================

def render_theme_controls():

    with st.sidebar:

        st.divider()

        st.markdown("### 🎨 Appearance")

        theme = st.selectbox(
            "Color Theme",
            ["Dark", "Light"],
            key="aeropulse_theme",
        )

        glass = st.toggle(
            "Glassmorphism",
            value=True,
            key="aeropulse_glass",
        )

    return theme, glass


# ==========================================================
# GLOBAL CSS
# ==========================================================

def apply_global_styles(theme="Dark", glass=True):

    is_dark = theme == "Dark"

    if is_dark:
        
        alert_background = "rgba(30, 58, 87, 0.75)"
        background = "#080D19"
        sidebar = "#0B1220"
        surface = "#111C30"
        text = "#F1F5F9"
        muted = "#94A3B8"
        border = "rgba(148, 163, 184, 0.16)"
        accent = "#38BDF8"
        secondary = "#818CF8"

        gradient = """
            radial-gradient(
                circle at 15% 10%,
                rgba(14, 165, 233, 0.12),
                transparent 35%
            ),
            radial-gradient(
                circle at 85% 25%,
                rgba(99, 102, 241, 0.10),
                transparent 35%
            ),
            #080D19
        """

    else:

        alert_background = "rgba(219, 234, 254, 0.90)"
        background = "#F1F5F9"
        sidebar = "#E8EEF7"
        surface = "#FFFFFF"
        text = "#172033"
        muted = "#64748B"
        border = "rgba(71, 85, 105, 0.16)"
        accent = "#0284C7"
        secondary = "#6366F1"

        gradient = """
            radial-gradient(
                circle at 15% 10%,
                rgba(56, 189, 248, 0.12),
                transparent 35%
            ),
            radial-gradient(
                circle at 85% 25%,
                rgba(129, 140, 248, 0.10),
                transparent 35%
            ),
            #F1F5F9
        """

    if glass:

        card_background = (
            "rgba(255,255,255,0.055)"
            if is_dark
            else "rgba(255,255,255,0.72)"
        )

        card_blur = "blur(18px)"

        card_shadow = (
            "0 8px 32px rgba(0,0,0,0.18)"
            if is_dark
            else "0 8px 32px rgba(15,23,42,0.07)"
        )

    else:

        card_background = surface
        card_blur = "none"

        card_shadow = (
            "0 3px 12px rgba(0,0,0,0.10)"
            if is_dark
            else "0 3px 12px rgba(15,23,42,0.05)"
        )

    css = f"""

    <style>

    /* ==========================================
       GLOBAL VARIABLES
    ========================================== */

    :root {{
        --ap-background: {background};
        --ap-sidebar: {sidebar};
        --ap-surface: {surface};
        --ap-text: {text};
        --ap-muted: {muted};
        --ap-border: {border};
        --ap-accent: {accent};
        --ap-secondary: {secondary};
        --ap-card: {card_background};
        --ap-shadow: {card_shadow};
        --ap-alert-bg: {alert_background};
    }}

    /* ==========================================
       APPLICATION BACKGROUND
    ========================================== */

    .stApp,
    [data-testid="stAppViewContainer"] {{
        background: {gradient};
        color: var(--ap-text);
    }}

    [data-testid="stHeader"] {{
        background: transparent;
    }}

    [data-testid="stMainBlockContainer"] {{
        max-width: 1500px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }}

    /* ==========================================
       SIDEBAR
    ========================================== */

    [data-testid="stSidebar"] {{
        background: {sidebar};
        border-right: 1px solid var(--ap-border);
    }}

    [data-testid="stSidebar"] > div:first-child {{
        background: transparent;
    }}

    [data-testid="stSidebar"] * {{
        color: var(--ap-text);
    }}

    /* ==========================================
       TYPOGRAPHY
    ========================================== */

    h1, h2, h3, h4 {{
        color: var(--ap-text) !important;
        font-weight: 750 !important;
        letter-spacing: -0.4px;
    }}

    p, label, li {{
        color: var(--ap-text);
    }}

    [data-testid="stCaptionContainer"] {{
        color: var(--ap-muted);
    }}

    /* ==========================================
       METRIC CARDS
    ========================================== */

    [data-testid="stMetric"] {{
        background: var(--ap-card);
        border: 1px solid var(--ap-border);
        border-radius: 16px;
        padding: 18px;
        box-shadow: var(--ap-shadow);
        backdrop-filter: {card_blur};
        -webkit-backdrop-filter: {card_blur};
        transition: transform 0.2s ease,
                    border-color 0.2s ease;
    }}

    [data-testid="stMetric"]:hover {{
        transform: translateY(-3px);
        border-color: var(--ap-accent);
    }}

    [data-testid="stMetricLabel"] {{
        color: var(--ap-muted) !important;
    }}

    [data-testid="stMetricValue"] {{
        color: var(--ap-text) !important;
        font-weight: 750;
    }}

    /* ==========================================
       BUTTONS
    ========================================== */

    .stButton > button,
    .stDownloadButton > button {{
        border-radius: 10px;
        border: 1px solid var(--ap-border);
        transition: all 0.2s ease;
    }}

    .stButton > button[kind="primary"] {{
        background: linear-gradient(
            120deg,
            var(--ap-accent),
            var(--ap-secondary)
        );
        color: white;
        border: none;
        font-weight: 700;
    }}

    .stButton > button:hover,
    .stDownloadButton > button:hover {{
        border-color: var(--ap-accent);
        transform: translateY(-2px);
    }}

    /* ==========================================
       INPUTS
    ========================================== */

    [data-baseweb="select"] > div,
    [data-baseweb="input"] > div,
    [data-baseweb="textarea"] {{
        background: var(--ap-card);
        border-color: var(--ap-border);
        border-radius: 10px;
    }}

    /* ==========================================
       TABS
    ========================================== */

    .stTabs [data-baseweb="tab-list"] {{
        gap: 8px;
        border-bottom: 1px solid var(--ap-border);
    }}

    .stTabs [data-baseweb="tab"] {{
        border-radius: 9px 9px 0 0;
        padding: 10px 16px;
    }}

    .stTabs [aria-selected="true"] {{
        color: var(--ap-accent) !important;
        border-bottom: 2px solid var(--ap-accent);
    }}

    /* ==========================================
       EXPANDERS
    ========================================== */

    [data-testid="stExpander"] {{
        background: var(--ap-card);
        border: 1px solid var(--ap-border);
        border-radius: 14px;
        box-shadow: var(--ap-shadow);
        backdrop-filter: {card_blur};
    }}

    /* ==========================================
       DATA TABLES
    ========================================== */

    [data-testid="stDataFrame"] {{
        border: 1px solid var(--ap-border);
        border-radius: 12px;
        overflow: hidden;
    }}
    /* ==========================================
       ALERTS - LIGHT AND DARK THEME FIX
    ========================================== */

    [data-testid="stAlert"] {{
        background: var(--ap-alert-bg) !important;
        color: var(--ap-text) !important;

        border: 1px solid var(--ap-border) !important;
        border-radius: 12px;

        backdrop-filter: blur(18px);
        -webkit-backdrop-filter: blur(18px);

        box-shadow: var(--ap-shadow);
    }}

    /* Alert message text */

    [data-testid="stAlert"] p,
    [data-testid="stAlert"] span,
    [data-testid="stAlert"] div,
    [data-testid="stAlert"] [data-testid="stMarkdownContainer"] {{
        color: var(--ap-text) !important;
    }}

    /* Alert links */

    [data-testid="stAlert"] a {{
        color: var(--ap-accent) !important;
    }}

    /* ==========================================
       DIVIDERS
    ========================================== */

    hr {{
        border-color: var(--ap-border);
    }}

    /* ==========================================
       RESPONSIVE DESIGN
    ========================================== */

    @media (max-width: 768px) {{

        [data-testid="stMainBlockContainer"] {{
            padding: 1rem 0.8rem 2rem 0.8rem;
        }}

        [data-testid="stMetric"] {{
            padding: 12px;
        }}

        h1 {{
            font-size: 1.8rem !important;
        }}

        h2 {{
            font-size: 1.4rem !important;
        }}
    }}

    </style>
    """

    st.markdown(
        css,
        unsafe_allow_html=True,
    )
