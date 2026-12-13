"""Theme-aware Plotly visualization for AEROPULSE AI."""

import streamlit as st


THEMES = {
    "Light": {
        "paper": "#FFFFFF",
        "plot": "#FFFFFF",
        "text": "#172033",
        "muted": "#526176",
        "grid": "rgba(71,85,105,0.16)",
        "border": "#D6DEE8",
        "hover": "#FFFFFF",
        "colors": [
            "#0369A1",
            "#7C3AED",
            "#047857",
            "#B45309",
            "#BE123C",
            "#0F766E",
        ],
    },
    "Dark": {
        "paper": "#080D19",
        "plot": "#0D1524",
        "text": "#F1F5F9",
        "muted": "#B6C2D2",
        "grid": "rgba(148,163,184,0.22)",
        "border": "#34445B",
        "hover": "#17243A",
        "colors": [
            "#38BDF8",
            "#A78BFA",
            "#34D399",
            "#FBBF24",
            "#FB7185",
            "#2DD4BF",
        ],
    },
}


def get_chart_theme():
    theme = st.session_state.get(
        "aeropulse_theme", "Dark"
    )

    return THEMES.get(theme, THEMES["Dark"])


def style_plotly_figure(fig, title=None, height=450):
    """Apply consistent colours and typography to a Plotly figure."""

    theme = get_chart_theme()

    try:
        existing_title = fig.layout.title.text
    except Exception:
        existing_title = None

    fig.update_layout(
        title={
            "text": title or existing_title or "Air Quality Analysis",
            "x": 0.02,
            "xanchor": "left",
            "font": {
                "size": 20,
                "color": theme["text"],
            },
        },

        font={
            "family": "Inter, Segoe UI, Arial, sans-serif",
            "size": 13,
            "color": theme["text"],
        },

        colorway=theme["colors"],

        paper_bgcolor=theme["paper"],
        plot_bgcolor=theme["plot"],

        height=height,

        margin={
            "l": 65,
            "r": 30,
            "t": 85,
            "b": 65,
        },

        hoverlabel={
            "bgcolor": theme["hover"],
            "bordercolor": theme["border"],
            "font": {
                "color": theme["text"],
                "size": 13,
            },
        },

        legend={
            "font": {
                "color": theme["text"],
                "size": 12,
            },
            "bgcolor": "rgba(0,0,0,0)",
        },
    )

    fig.update_xaxes(
        showgrid=True,
        gridcolor=theme["grid"],
        zeroline=False,
        linecolor=theme["border"],
        tickfont={"color": theme["muted"]},
        title_font={"color": theme["text"]},
        automargin=True,
    )

    fig.update_yaxes(
        showgrid=True,
        gridcolor=theme["grid"],
        zeroline=False,
        linecolor=theme["border"],
        tickfont={"color": theme["muted"]},
        title_font={"color": theme["text"]},
        automargin=True,
    )

    return fig


def render_plotly_chart(fig, **kwargs):
    """Render a theme-aware Plotly chart."""

    title = kwargs.pop("title", None)
    height = kwargs.pop("height", 450)

    fig = style_plotly_figure(
        fig,
        title=title,
        height=height,
    )

    kwargs.setdefault("use_container_width", True)

    return st.plotly_chart(
        fig,
        theme=None,
        **kwargs,
    )
