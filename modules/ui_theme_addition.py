"""Append this helper to the bottom of modules/ui_theme.py."""
import streamlit as st



def display_dataframe(data, **kwargs):
    """Display a dataframe with explicit colours matching the in-app theme.

    Pandas Styler is supported by Streamlit's interactive dataframe renderer.
    This avoids relying on CSS selectors that cannot reach its canvas cells.
    """
    import pandas as pd

    dark = st.session_state.get("aeropulse_theme", "Dark") == "Dark"

    if dark:
        body_bg = "#101827"
        alternate_bg = "#141F31"
        header_bg = "#1B2A40"
        text_color = "#F1F5F9"
        header_text = "#FFFFFF"
        border_color = "#34445B"
    else:
        body_bg = "#FFFFFF"
        alternate_bg = "#F6F8FB"
        header_bg = "#E9EFF6"
        text_color = "#172033"
        header_text = "#172033"
        border_color = "#D6DEE8"

    if isinstance(data, pd.DataFrame):
        styled = (
            data.style
            .set_properties(
                **{
                    "background-color": body_bg,
                    "color": text_color,
                    "border-color": border_color,
                    "font-size": "13px",
                }
            )
            .set_table_styles(
                [
                    {
                        "selector": "th",
                        "props": [
                            ("background-color", header_bg),
                            ("color", header_text),
                            ("font-weight", "700"),
                            ("border-color", border_color),
                        ],
                    },
                    {
                        "selector": "td",
                        "props": [
                            ("border-color", border_color),
                            ("color", text_color),
                        ],
                    },
                    {
                        "selector": "tbody tr:nth-child(even) td",
                        "props": [("background-color", alternate_bg)],
                    },
                    {
                        "selector": "table",
                        "props": [
                            ("border-collapse", "collapse"),
                            ("width", "100%"),
                        ],
                    },
                ]
            )
        )
        return st.dataframe(styled, **kwargs)

    return st.dataframe(data, **kwargs)
