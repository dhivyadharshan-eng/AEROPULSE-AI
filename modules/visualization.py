"""Shared, theme-aware Plotly chart helpers for AEROPULSE AI."""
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
