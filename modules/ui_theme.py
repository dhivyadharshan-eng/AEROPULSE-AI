"""
AEROPULSE AI — Phase 6C
Centralized theme-aware glass UI.
Keeps the existing Dark/Light and Glassmorphism controls.
"""
import streamlit as st
import plotly.io as pio


def render_theme_controls():
    with st.sidebar:
        st.divider()
        st.markdown("### 🎨 Appearance")
        theme = st.selectbox(
            "Color Theme", ["Dark", "Light"], key="aeropulse_theme"
        )
        glass = st.toggle(
            "Glassmorphism", value=True, key="aeropulse_glass"
        )
    return theme, glass


def apply_global_styles(theme="Dark", glass=True):
    is_dark = theme == "Dark"

    if is_dark:
        background, sidebar, surface = "#080D19", "#0B1220", "#111C30"
        text, muted = "#F1F5F9", "#A8B6C9"
        border = "rgba(148,163,184,0.22)"
        accent, secondary = "#38BDF8", "#818CF8"
        input_bg, alert_bg = "#17243A", "rgba(30,58,87,0.92)"
        button_bg = "rgba(30,48,72,0.78)" if glass else "#17243A"
        button_hover = "rgba(56,189,248,0.20)" if glass else "#223B59"
        card_bg = "rgba(255,255,255,0.065)" if glass else surface
        nav_bg = "rgba(255,255,255,0.045)" if glass else surface
        gradient = """radial-gradient(circle at 15% 10%, rgba(14,165,233,.12), transparent 35%),
                      radial-gradient(circle at 85% 25%, rgba(99,102,241,.10), transparent 35%), #080D19"""
        shadow = "0 10px 30px rgba(0,0,0,.24)"
        blur = "blur(18px)" if glass else "none"
    else:
        background, sidebar, surface = "#F1F5F9", "#E8EEF7", "#FFFFFF"
        text, muted = "#172033", "#526176"
        border = "rgba(71,85,105,0.20)"
        accent, secondary = "#0284C7", "#6366F1"
        input_bg, alert_bg = "#FFFFFF", "#E8F1FC"
        button_bg = "rgba(255,255,255,.78)" if glass else "#FFFFFF"
        button_hover = "rgba(2,132,199,.10)" if glass else "#E8F4FC"
        card_bg = "rgba(255,255,255,.76)" if glass else surface
        nav_bg = "rgba(255,255,255,.62)" if glass else surface
        gradient = """radial-gradient(circle at 15% 10%, rgba(56,189,248,.12), transparent 35%),
                      radial-gradient(circle at 85% 25%, rgba(129,140,248,.10), transparent 35%), #F1F5F9"""
        shadow = "0 10px 30px rgba(15,23,42,.08)"
        blur = "blur(18px)" if glass else "none"

    # Make Plotly Express charts that do not specify a template follow the UI theme.
    pio.templates.default = "plotly_dark" if is_dark else "plotly_white"

    css = f"""
    <style>
    :root {{
      --ap-background:{background}; --ap-sidebar:{sidebar}; --ap-surface:{surface};
      --ap-text:{text}; --ap-muted:{muted}; --ap-border:{border};
      --ap-accent:{accent}; --ap-secondary:{secondary}; --ap-input-bg:{input_bg};
      --ap-alert-bg:{alert_bg}; --ap-button-bg:{button_bg}; --ap-button-hover:{button_hover};
      --ap-card:{card_bg}; --ap-nav-bg:{nav_bg}; --ap-shadow:{shadow}; --ap-blur:{blur};
    }}
    html, body, .stApp, [data-testid="stAppViewContainer"] {{
      background:{gradient}; color:var(--ap-text)!important;
    }}
    [data-testid="stHeader"] {{background:transparent;}}
    [data-testid="stMainBlockContainer"] {{max-width:1500px;padding-top:2rem;padding-bottom:3rem;}}
    .stApp p,.stApp label,.stApp li,.stApp h1,.stApp h2,.stApp h3,.stApp h4,
    .stApp [data-testid="stMarkdownContainer"] {{color:var(--ap-text);}}
    .stApp [data-testid="stCaptionContainer"],.stApp small {{color:var(--ap-muted)!important;}}

    [data-testid="stSidebar"] {{background:{sidebar};border-right:1px solid var(--ap-border);}}
    [data-testid="stSidebar"]>div:first-child {{background:transparent;}}
    [data-testid="stSidebar"] p,[data-testid="stSidebar"] label,
    [data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3
    {{color:var(--ap-text)!important;}}

    /* Streamlit multipage sidebar navigation */
    [data-testid="stSidebarNav"] a {{
      border:1px solid transparent;border-radius:13px;margin:4px 5px;padding:9px 12px;
      background:transparent;transition:transform .22s ease,background .22s ease,
      border-color .22s ease,box-shadow .22s ease; color:var(--ap-text)!important;
    }}
    [data-testid="stSidebarNav"] a:hover {{
      transform:translateX(3px) scale(1.025);background:var(--ap-nav-bg);
      border-color:var(--ap-border);box-shadow:var(--ap-shadow);
      backdrop-filter:var(--ap-blur);-webkit-backdrop-filter:var(--ap-blur);
    }}
    [data-testid="stSidebarNav"] a[aria-current="page"] {{
      background:var(--ap-nav-bg);border:1px solid var(--ap-border);
      box-shadow:inset 3px 0 0 var(--ap-accent),var(--ap-shadow);
      backdrop-filter:var(--ap-blur);-webkit-backdrop-filter:var(--ap-blur);
    }}
    [data-testid="stSidebarNav"] a span,[data-testid="stSidebarNav"] a p
    {{color:var(--ap-text)!important;}}

    /* Inputs */
    [data-baseweb="input"]>div,[data-baseweb="textarea"],.stNumberInput input,
    .stTextInput input,.stTextArea textarea {{
      background:var(--ap-input-bg)!important;color:var(--ap-text)!important;
      border-color:var(--ap-border)!important;border-radius:10px;
      -webkit-text-fill-color:var(--ap-text)!important;
    }}
    [data-baseweb="input"] input,[data-baseweb="textarea"] textarea {{
      color:var(--ap-text)!important;-webkit-text-fill-color:var(--ap-text)!important;
      caret-color:var(--ap-accent);
    }}
    [data-baseweb="select"]>div {{background:var(--ap-input-bg)!important;border-color:var(--ap-border)!important;}}
    [data-baseweb="select"] * {{color:var(--ap-text)!important;}}
    [role="listbox"],[role="option"] {{background:var(--ap-surface)!important;color:var(--ap-text)!important;}}

    /* Metric and content cards */
    [data-testid="stMetric"],[data-testid="stExpander"] {{
      background:var(--ap-card)!important;border:1px solid var(--ap-border);
      border-radius:16px;box-shadow:var(--ap-shadow);
      backdrop-filter:var(--ap-blur);-webkit-backdrop-filter:var(--ap-blur);
    }}
    [data-testid="stMetric"] {{padding:18px;}}
    [data-testid="stMetricLabel"] {{color:var(--ap-muted)!important;}}
    [data-testid="stMetricValue"] {{color:var(--ap-text)!important;}}

    /* Alerts */
    [data-testid="stAlert"] {{
      background:var(--ap-alert-bg)!important;color:var(--ap-text)!important;
      border:1px solid var(--ap-border)!important;border-radius:14px!important;
      box-shadow:var(--ap-shadow)!important;backdrop-filter:var(--ap-blur);
    }}
    [data-testid="stAlert"]>div,[data-testid="stAlert"] [data-testid="stMarkdownContainer"] {{background:transparent!important;}}
    [data-testid="stAlert"] p,[data-testid="stAlert"] span,[data-testid="stAlert"] div,
    [data-testid="stAlert"] strong,[data-testid="stAlert"] li {{color:var(--ap-text)!important;-webkit-text-fill-color:var(--ap-text)!important;}}
    [data-testid="stAlert"] svg {{color:var(--ap-accent)!important;fill:currentColor;}}
    [data-testid="stAlert"] a {{color:var(--ap-accent)!important;}}

    /* All standard and download buttons */
    .stButton>button,.stDownloadButton>button,[data-testid="stFormSubmitButton"] button {{
      background:var(--ap-button-bg)!important;color:var(--ap-text)!important;
      border:1px solid var(--ap-border)!important;border-radius:13px!important;
      font-weight:600;box-shadow:var(--ap-shadow);
      backdrop-filter:var(--ap-blur);-webkit-backdrop-filter:var(--ap-blur);
      transition:transform .22s cubic-bezier(.2,.8,.2,1),box-shadow .22s ease,
      background .22s ease,border-color .22s ease;
    }}
    .stButton>button:hover,.stDownloadButton>button:hover,
    [data-testid="stFormSubmitButton"] button:hover {{
      background:var(--ap-button-hover)!important;border-color:var(--ap-accent)!important;
      transform:translateY(-2px) scale(1.035);box-shadow:0 12px 28px rgba(2,132,199,.18);
    }}
    .stButton>button:active,.stDownloadButton>button:active {{
      transform:translateY(0) scale(.975);
    }}
    .stButton>button[kind="primary"] {{
      background:linear-gradient(120deg,var(--ap-accent),var(--ap-secondary))!important;
      color:#fff!important;border:0!important;font-weight:700;
    }}
    .stButton>button:focus-visible,.stDownloadButton>button:focus-visible {{
      outline:3px solid var(--ap-accent)!important;outline-offset:2px;
    }}

    /* AI module horizontal radio navigation — render as glass pills */
    [data-testid="stRadio"] [role="radiogroup"] {{gap:9px;flex-wrap:wrap;}}
    [data-testid="stRadio"] [role="radio"] {{
      border:1px solid var(--ap-border);border-radius:999px;padding:8px 14px;
      background:var(--ap-nav-bg);box-shadow:var(--ap-shadow);
      backdrop-filter:var(--ap-blur);-webkit-backdrop-filter:var(--ap-blur);
      transition:transform .2s ease,background .2s ease,border-color .2s ease,box-shadow .2s ease;
    }}
    [data-testid="stRadio"] [role="radio"]:hover {{
      transform:translateY(-2px) scale(1.035);border-color:var(--ap-accent);
      box-shadow:0 10px 24px rgba(2,132,199,.16);
    }}
    [data-testid="stRadio"] [role="radio"][aria-checked="true"] {{
      border-color:var(--ap-accent);background:var(--ap-button-hover);
      box-shadow:inset 0 0 0 1px var(--ap-accent),var(--ap-shadow);
    }}
    [data-testid="stRadio"] [role="radio"] p {{color:var(--ap-text)!important;}}

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {{gap:8px;border-bottom:1px solid var(--ap-border);}}
    .stTabs [data-baseweb="tab"] {{
      color:var(--ap-text)!important;border-radius:11px 11px 0 0;padding:10px 16px;
      transition:background .2s ease,transform .2s ease;
    }}
    .stTabs [data-baseweb="tab"]:hover {{background:var(--ap-nav-bg);transform:translateY(-1px);}}
    .stTabs [aria-selected="true"] {{color:var(--ap-accent)!important;border-bottom:2px solid var(--ap-accent);}}

    /* Tables: style the frame and native Streamlit table surfaces */
    [data-testid="stDataFrame"],[data-testid="stTable"] {{
      border:1px solid var(--ap-border);border-radius:13px;overflow:hidden;
      background:var(--ap-card);
    }}
    [data-testid="stTable"] table {{color:var(--ap-text)!important;}}
    [data-testid="stTable"] th {{background:var(--ap-nav-bg)!important;color:var(--ap-text)!important;}}
    hr {{border-color:var(--ap-border);}}

    @media (prefers-reduced-motion:reduce) {{
      *,*::before,*::after {{transition:none!important;animation:none!important;scroll-behavior:auto!important;}}
    }}
    @media(max-width:768px) {{
      [data-testid="stMainBlockContainer"] {{padding:1rem .8rem 2rem;}}
      [data-testid="stMetric"] {{padding:12px;}}
      h1 {{font-size:1.8rem!important;}} h2 {{font-size:1.4rem!important;}}
      [data-testid="stRadio"] [role="radio"] {{padding:7px 10px;}}
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)
