"""
AEROPULSE AI
Phase 6B — Global UI Theme System
Fixed:
- Light theme text visibility
- Streamlit input visibility
- Alert visibility
- Independent Glassmorphism toggle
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
# GLOBAL STYLING
# ==========================================================

def apply_global_styles(theme="Dark", glass=True):

    is_dark = theme == "Dark"

    # ------------------------------------------------------
    # DARK THEME
    # ------------------------------------------------------

    if is_dark:

        background = "#080D19"
        sidebar = "#0B1220"
        surface = "#111C30"

        text = "#F1F5F9"
        muted = "#94A3B8"

        border = "rgba(148,163,184,0.20)"

        accent = "#38BDF8"
        secondary = "#818CF8"

        input_background = "#17243A"

        alert_background = "rgba(30,58,87,0.90)"

        gradient = """
            radial-gradient(
                circle at 15% 10%,
                rgba(14,165,233,0.12),
                transparent 35%
            ),
            radial-gradient(
                circle at 85% 25%,
                rgba(99,102,241,0.10),
                transparent 35%
            ),
            #080D19
        """

    # ------------------------------------------------------
    # LIGHT THEME
    # ------------------------------------------------------

    else:

        background = "#F1F5F9"
        sidebar = "#E8EEF7"
        surface = "#FFFFFF"

        text = "#172033"
        muted = "#475569"

        border = "rgba(71,85,105,0.20)"

        accent = "#0284C7"
        secondary = "#6366F1"

        input_background = "#FFFFFF"

        alert_background = "#E8F1FC"

        gradient = """
            radial-gradient(
                circle at 15% 10%,
                rgba(56,189,248,0.12),
                transparent 35%
            ),
            radial-gradient(
                circle at 85% 25%,
                rgba(129,140,248,0.10),
                transparent 35%
            ),
            #F1F5F9
        """

    # ------------------------------------------------------
    # GLASSMORPHISM
    # ------------------------------------------------------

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

    # ======================================================
    # CSS
    # ======================================================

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
        --ap-input-bg: {input_background};
        --ap-alert-bg: {alert_background};

        --ap-shadow: {card_shadow};
        --ap-blur: {card_blur};
    }}

    /* ==========================================
       APPLICATION BACKGROUND
    ========================================== */

    html,
    body,
    .stApp,
    [data-testid="stAppViewContainer"] {{
        background: {gradient};
        color: var(--ap-text) !important;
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
       GLOBAL TEXT VISIBILITY
    ========================================== */

    .stApp p,
    .stApp label,
    .stApp li,
    .stApp h1,
    .stApp h2,
    .stApp h3,
    .stApp h4,
    .stApp [data-testid="stMarkdownContainer"] {{
        color: var(--ap-text);
    }}

    .stApp [data-testid="stCaptionContainer"],
    .stApp small {{
        color: var(--ap-muted) !important;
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

    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {{
        color: var(--ap-text) !important;
    }}

    /* ==========================================
       INPUTS — NUMBER, TEXT AND TEXTAREA
    ========================================== */

    [data-baseweb="input"] > div,
    [data-baseweb="textarea"],
    .stNumberInput input,
    .stTextInput input,
    .stTextArea textarea {{
        background: var(--ap-input-bg) !important;
        color: var(--ap-text) !important;
        border-color: var(--ap-border) !important;
        border-radius: 10px;
        -webkit-text-fill-color: var(--ap-text) !important;
    }}

    [data-baseweb="input"] input,
    [data-baseweb="textarea"] textarea {{
        color: var(--ap-text) !important;
        -webkit-text-fill-color: var(--ap-text) !important;
        caret-color: var(--ap-accent);
    }}

    /* ==========================================
       SELECTBOX AND DROPDOWN
    ========================================== */

    [data-baseweb="select"] > div {{
        background: var(--ap-input-bg) !important;
        border-color: var(--ap-border) !important;
        color: var(--ap-text) !important;
    }}

    [data-baseweb="select"] * {{
        color: var(--ap-text) !important;
    }}

    [role="listbox"],
    [role="option"] {{
        background: var(--ap-surface) !important;
        color: var(--ap-text) !important;
    }}

    /* ==========================================
       SLIDERS
    ========================================== */

    [data-testid="stSlider"] {{
        color: var(--ap-accent);
    }}

    /* ==========================================
       METRIC CARDS
    ========================================== */

    [data-testid="stMetric"] {{
        background: var(--ap-card) !important;
        border: 1px solid var(--ap-border);
        border-radius: 16px;
        padding: 18px;
        box-shadow: var(--ap-shadow);

        backdrop-filter: var(--ap-blur);
        -webkit-backdrop-filter: var(--ap-blur);
    }}

    [data-testid="stMetricLabel"] {{
        color: var(--ap-muted) !important;
    }}

    [data-testid="stMetricValue"] {{
        color: var(--ap-text) !important;
    }}

/* ==========================================
   ALERTS — GLOBAL THEME FIX
========================================== */

[data-testid="stAlert"] {{
    background-color: var(--ap-alert-bg) !important;
    color: var(--ap-text) !important;
    border: 1px solid var(--ap-border) !important;
    border-radius: 14px !important;
    box-shadow: var(--ap-shadow) !important;
    backdrop-filter: var(--ap-blur);
    -webkit-backdrop-filter: var(--ap-blur);
}}

/* Remove conflicting native alert backgrounds */

[data-testid="stAlert"] > div,
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] {{
    background: transparent !important;
}}

/* Force readable alert text */

[data-testid="stAlert"] p,
[data-testid="stAlert"] span,
[data-testid="stAlert"] div,
[data-testid="stAlert"] strong,
[data-testid="stAlert"] li {{
    color: var(--ap-text) !important;
    -webkit-text-fill-color: var(--ap-text) !important;
}}

/* Alert icons */

[data-testid="stAlert"] svg {{
    color: var(--ap-accent) !important;
    fill: currentColor;
}}

/* Alert links */

[data-testid="stAlert"] a {{
    color: var(--ap-accent) !important;
}}


    /* ==========================================
       BUTTONS
    ========================================== */

    .stButton > button,
    .stDownloadButton > button {{
        border-radius: 10px;
        border: 1px solid var(--ap-border);
        color: var(--ap-text);
        transition: all 0.2s ease;
    }}

    .stButton > button[kind="primary"] {{
        background: linear-gradient(
            120deg,
            var(--ap-accent),
            var(--ap-secondary)
        ) !important;

        color: #FFFFFF !important;
        border: none;
        font-weight: 700;
    }}

    .stButton > button:hover,
    .stDownloadButton > button:hover {{
        border-color: var(--ap-accent);
        transform: translateY(-2px);
    }}

    /* ==========================================
       TABS
    ========================================== */

    .stTabs [data-baseweb="tab-list"] {{
        gap: 8px;
        border-bottom: 1px solid var(--ap-border);
    }}

    .stTabs [data-baseweb="tab"] {{
        color: var(--ap-text) !important;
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
        background: var(--ap-card) !important;
        border: 1px solid var(--ap-border);
        border-radius: 14px;
        box-shadow: var(--ap-shadow);

        backdrop-filter: var(--ap-blur);
        -webkit-backdrop-filter: var(--ap-blur);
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
       DIVIDERS
    ========================================== */

    hr {{
        border-color: var(--ap-border);
    }}

    /* ==========================================
       RESPONSIVE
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
