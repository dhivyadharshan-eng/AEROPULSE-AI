"""Theme-aware dataframe styling for AEROPULSE AI."""

import pandas as pd
import streamlit as st


TABLE_THEMES = {
    "Light": {
        "background": "#FFFFFF",
        "alternate": "#F5F8FC",
        "header": "#E8EEF6",
        "text": "#172033",
        "border": "#D6DEE8",
    },

    "Dark": {
        "background": "#101827",
        "alternate": "#142033",
        "header": "#1B2A40",
        "text": "#F1F5F9",
        "border": "#34445B",
    },
}


def display_dataframe(data, **kwargs):
    """Display readable interactive tables in both themes."""

    if not isinstance(data, pd.DataFrame):
        return st.dataframe(data, **kwargs)

    theme_name = st.session_state.get(
        "aeropulse_theme", "Dark"
    )

    theme = TABLE_THEMES.get(
        theme_name,
        TABLE_THEMES["Dark"],
    )

    styled = data.style.format(
        precision=2,
        thousands=",",
        na_rep="—",
    )

    styled = styled.set_properties(
        **{
            "background-color": theme["background"],
            "color": theme["text"],
            "border-color": theme["border"],
            "font-size": "13px",
            "padding": "8px 10px",
        }
    )

    styled = styled.set_table_styles([
        {
            "selector": "th",
            "props": [
                ("background-color", theme["header"]),
                ("color", theme["text"]),
                ("font-weight", "700"),
                ("border-color", theme["border"]),
                ("padding", "10px"),
            ],
        },
        {
            "selector": "tbody tr:nth-child(even) td",
            "props": [
                ("background-color", theme["alternate"]),
            ],
        },
    ])

    kwargs.setdefault("use_container_width", True)

    return st.dataframe(
        styled,
        **kwargs,
    )
