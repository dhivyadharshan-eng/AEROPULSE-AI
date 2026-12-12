""""Theme-aware Plotly helpers for AEROPULSE AI.

Call render_plotly_chart() instead of st.plotly_chart() for charts that
must follow the in-app Light/Dark selector.
"""
import streamlit as st


def is_dark_theme():
    return st.session_state.get("aeropulse_theme", "Dark") == "Dark"


def style_plotly_figure(fig, title=None, height=430):
    """Apply explicit Plotly colours so the selected app theme is respected."""
    dark = is_dark_theme()

    if dark:
        page_bg = "#080D19"
        plot_bg = "#0D1524"
        text = "#F1F5F9"
        muted = "#B6C2D2"
        grid = "rgba(148,163,184,0.22)"
        hover_bg = "#17243A"
        hover_text = "#F8FAFC"
        template = "plotly_dark"
    else:
        page_bg = "#FFFFFF"
        plot_bg = "#FFFFFF"
        text = "#172033"
        muted = "#526176"
        grid = "rgba(71,85,105,0.18)"
        hover_bg = "#FFFFFF"
        hover_text = "#172033"
        template = "plotly_white"

    existing_title = None
    try:
        existing_title = fig.layout.title.text
    except Exception:
        pass

    fig.update_layout(
        template=template,
        title=dict(
            text=title or existing_title or "",
            x=0.02,
            xanchor="left",
            font=dict(size=19, color=text),
        ),
        font=dict(
            family="Inter, Segoe UI, sans-serif",
            size=12,
            color=text,
        ),
        paper_bgcolor=page_bg,
        plot_bgcolor=plot_bg,
        height=height,
        margin=dict(l=24, r=24, t=76, b=48),
        hovermode="closest",
        legend=dict(
            title=None,
            bgcolor="rgba(0,0,0,0)",
            font=dict(color=text, size=11),
        ),
        hoverlabel=dict(
            bgcolor=hover_bg,
            bordercolor=grid,
            font=dict(color=hover_text, size=12),
        ),
        coloraxis_colorbar=dict(
            tickfont=dict(color=text),
            title_font=dict(color=text),
        ),
    )

    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        linecolor=grid,
        tickfont=dict(color=muted),
        title_font=dict(color=text),
        automargin=True,
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=grid,
        zeroline=False,
        linecolor=grid,
        tickfont=dict(color=muted),
        title_font=dict(color=text),
        automargin=True,
    )

    # Keep map panels legible without replacing their selected map tile layer.
    fig.update_geos(
        bgcolor=page_bg,
        lakecolor=page_bg,
        landcolor=plot_bg,
        showland=True,
    )
    return fig


def render_plotly_chart(fig, **kwargs):
    """Render a styled Plotly figure without Streamlit overriding its theme."""
    kwargs.setdefault("use_container_width", True)
    return st.plotly_chart(fig, theme=None, **kwargs)
""Shared, theme-aware Plotly chart helpers for AEROPULSE AI."""
import streamlit as st
import plotly.express as px


def current_plotly_template():
    return "plotly_dark" if st.session_state.get("aeropulse_theme", "Dark") == "Dark" else "plotly_white"


def style_plotly_figure(fig, title=None, height=430):
    """Apply consistent readable chart styling without changing chart data."""
    dark = st.session_state.get("aeropulse_theme", "Dark") == "Dark"
    template = "plotly_dark" if dark else "plotly_white"
    text = "#E8EEF7" if dark else "#172033"
    muted = "#A8B6C9" if dark else "#526176"
    grid = "rgba(148,163,184,0.16)" if dark else "rgba(71,85,105,0.14)"
    paper = "rgba(0,0,0,0)" if st.session_state.get("aeropulse_glass", True) else ("#080D19" if dark else "#FFFFFF")
    plot = "rgba(8,13,25,0.48)" if dark else "rgba(255,255,255,0.72)"

    fig.update_layout(
        template=template,
        title=dict(text=title or fig.layout.title.text, x=0.02, xanchor="left",
                   font=dict(size=18, color=text)),
        font=dict(family="Inter, Segoe UI, sans-serif", size=12, color=text),
        paper_bgcolor=paper,
        plot_bgcolor=plot,
        height=height,
        margin=dict(l=24, r=24, t=72, b=42),
        hovermode="x unified",
        legend=dict(title=None, bgcolor="rgba(0,0,0,0)", font=dict(color=text)),
        hoverlabel=dict(bgcolor="#17243A" if dark else "#FFFFFF",
                        font=dict(color="#F8FAFC" if dark else "#172033")),
    )
    fig.update_xaxes(
        showgrid=False, zeroline=False, linecolor=grid,
        tickfont=dict(color=muted), title_font=dict(color=text),
    )
    fig.update_yaxes(
        showgrid=True, gridcolor=grid, zeroline=False,
        linecolor=grid, tickfont=dict(color=muted),
        title_font=dict(color=text),
    )
    return fig


def pollutant_time_chart(df, parameter, title=None):
    data = df[df["pollutant"] == parameter].copy()
    if data.empty:
        return None
    fig = px.scatter(
        data, x="timestamp", y="value", color="station",
        title=title or f"{parameter.upper()} Monitoring",
        labels={
            "timestamp": "Observation time (UTC)",
            "value": "Measured concentration",
            "station": "Monitoring station",
        },
    )
    return style_plotly_figure(fig)


def station_comparison_chart(df, parameter):
    data = df[df["pollutant"] == parameter].copy()
    if data.empty:
        return None
    summary = (
        data.groupby("station")["value"].mean().reset_index()
        .sort_values("value")
    )
    fig = px.bar(
        summary, x="value", y="station", orientation="h",
        title=f"Average {parameter.upper()} by Monitoring Station",
        labels={"value": "Average measured concentration", "station": "Monitoring station"},
        text_auto=".2f",
    )
    return style_plotly_figure(fig)
