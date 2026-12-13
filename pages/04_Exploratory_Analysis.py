
import streamlit as st
from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from modules.data_cleaning import clean_openaq_data
from modules.eda import (
    pollutant_summary,
    station_comparison,
    pollutant_trend,
    pollutant_correlation,
)


st.set_page_config(
    page_title="Exploratory Analysis | AeroPulse AI",
    page_icon="📊",
    layout="wide",
)

st.title("📊 Exploratory Data Analysis")

st.caption(
    "Discover pollution patterns, pollutant distributions "
    "and monitoring-station differences."
)

st.info(
    "Analysis uses processed real OpenAQ observations only. "
    "Virtual IoT readings, historical uploads and AI predictions "
    "are not included."
)


@st.cache_data(ttl=300)
def get_analysis_data():

    cleaned, report = clean_openaq_data()

    return cleaned, report


try:

    with st.spinner("Loading and preparing OpenAQ observations..."):
        df, quality_report = get_analysis_data()

except Exception as error:

    st.error(f"Unable to load analysis data: {error}")
    st.stop()


if df.empty:

    st.warning(
        "No valid OpenAQ observations are currently available."
    )
    st.stop()


st.subheader("Dataset Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Processed observations",
    f"{len(df):,}",
)

col2.metric(
    "Pollutants monitored",
    df["pollutant"].nunique(),
)

col3.metric(
    "Monitoring sensors",
    df["sensor_id"].nunique(),
)

col4.metric(
    "Potential outliers",
    f"{quality_report.get('potential_outliers', 0):,}",
)


st.divider()

# --------------------------------------------------
# POLLUTANT FILTERS
# --------------------------------------------------

st.subheader("Analysis Filters")

units = sorted(
    df["unit"].dropna().astype(str).unique().tolist()
)

selected_unit = st.selectbox(
    "Select measurement unit",
    units,
)

unit_df = df[
    df["unit"].astype(str) == selected_unit
].copy()

pollutants = sorted(
    unit_df["pollutant"].dropna().unique().tolist()
)

selected_pollutants = st.multiselect(
    "Select pollutants",
    pollutants,
    default=pollutants,
)

filtered = unit_df[
    unit_df["pollutant"].isin(selected_pollutants)
].copy()


if filtered.empty:

    st.warning("Select at least one pollutant to view the analysis.")
    st.stop()


st.caption(
    f"All charts below use the selected measurement unit: "
    f"{selected_unit}."
)

# --------------------------------------------------
# POLLUTANT STATISTICS
# --------------------------------------------------

st.divider()
st.subheader("1. Pollutant Statistical Summary")

st.write(
    "This table summarizes the observed pollution values. "
    "Mean shows the average, median shows the middle value, "
    "and maximum shows the highest recorded observation."
)

summary = pollutant_summary(filtered)

display_dataframe(
    summary,
    use_container_width=True,
    hide_index=True,
)


# --------------------------------------------------
# DISTRIBUTION
# --------------------------------------------------

st.divider()
st.subheader("2. Pollutant Value Distribution")

st.write(
    "The box plot shows how pollutant readings are distributed. "
    "The middle line represents the median, while points outside "
    "the whiskers may indicate unusually high or low readings."
)

fig_distribution = px.box(
    filtered,
    x="pollutant",
    y="value",
    color="pollutant",
    points="outliers",
    labels={
        "pollutant": "Pollutant",
        "value": f"Measured concentration ({selected_unit})",
    },
    title="Distribution of Pollutant Measurements",
)

fig_distribution.update_layout(
    showlegend=False,
    xaxis_title="Pollutant",
    yaxis_title=f"Concentration ({selected_unit})",
)

render_plotly_chart(
    fig_distribution,
    use_container_width=True,
)


# --------------------------------------------------
# DAILY, WEEKLY, MONTHLY TRENDS
# --------------------------------------------------

st.divider()
st.subheader("3. Pollution Trends Over Time")

st.write(
    "These charts show how average pollutant concentrations "
    "change over time. Use the time interval selector to compare "
    "short-term and longer-term patterns."
)

trend_choice = st.radio(
    "Select trend interval",
    ["Daily", "Weekly", "Monthly"],
    horizontal=True,
)


frequency_map = {
    "Daily": "D",
    "Weekly": "W",
    "Monthly": "M",
}

trend = pollutant_trend(
    filtered,
    frequency_map[trend_choice],
)

if not trend.empty:

    fig_trend = px.line(
        trend,
        x="period",
        y="average_value",
        color="pollutant",
        markers=True,
        labels={
            "period": "Date",
            "average_value": f"Average concentration ({selected_unit})",
            "pollutant": "Pollutant",
        },
        title=f"{trend_choice} Average Pollution Trend",
    )

    fig_trend.update_layout(
        xaxis_title="Time period",
        yaxis_title=f"Average concentration ({selected_unit})",
        hovermode="x unified",
    )

    render_plotly_chart(
        fig_trend,
        use_container_width=True,
    )

else:

    st.info("Not enough observations to create the trend chart.")


# --------------------------------------------------
# STATION COMPARISON
# --------------------------------------------------

st.divider()
st.subheader("4. Monitoring Station Comparison")

st.write(
    "Compare average and maximum pollution readings across "
    "monitoring stations. This helps identify locations that "
    "may require closer investigation."
)

stations = station_comparison(filtered)

if not stations.empty:

    selected_station_pollutants = stations[
        stations["pollutant"].isin(selected_pollutants)
    ]

    fig_station = px.bar(
        selected_station_pollutants,
        x="station",
        y="average",
        color="pollutant",
        barmode="group",
        hover_data=[
            "maximum",
            "observations",
        ],
        labels={
            "station": "Monitoring station",
            "average": f"Average concentration ({selected_unit})",
            "pollutant": "Pollutant",
        },
        title="Average Pollution by Monitoring Station",
    )

    fig_station.update_layout(
        xaxis_title="Monitoring station",
        yaxis_title=f"Average concentration ({selected_unit})",
        xaxis_tickangle=-35,
    )

    render_plotly_chart(
        fig_station,
        use_container_width=True,
    )

    with st.expander("View Station Statistics"):
        display_dataframe(
            stations,
            use_container_width=True,
            hide_index=True,
        )

else:

    st.info("Station comparison is not available.")


# --------------------------------------------------
# CORRELATION
# --------------------------------------------------

st.divider()
st.subheader("5. Pollutant Correlation Analysis")

st.write(
    "Correlation measures how two pollutant measurements vary "
    "together. Values near +1 indicate a positive relationship, "
    "values near -1 indicate a negative relationship, and values "
    "near 0 indicate a weak linear relationship."
)

st.warning(
    "Correlation does not prove that one pollutant causes another. "
    "Results depend on overlapping hourly observations and the "
    "available monitoring locations."
)

correlation = pollutant_correlation(df)

if not correlation.empty:

    # Keep only selected pollutants and the selected unit.
    selected_series = [
        column
        for column in correlation.columns
        if column.split(" (")[0] in selected_pollutants
        and column.endswith(f"({selected_unit})")
    ]

    correlation = correlation.loc[
        selected_series,
        selected_series,
    ]

    if len(correlation.columns) >= 2:

        fig_corr = go.Figure(
            data=go.Heatmap(
                z=correlation.values,
                x=correlation.columns.tolist(),
                y=correlation.index.tolist(),
                zmin=-1,
                zmax=1,
                colorscale="RdBu",
                colorbar={
                    "title": "Correlation"
                },
                text=correlation.round(2).values,
                texttemplate="%{text}",
            )
        )

        fig_corr.update_layout(
            title="Hourly Pollutant Correlation",
            xaxis_title="Pollutant",
            yaxis_title="Pollutant",
            height=550,
        )

        render_plotly_chart(
            fig_corr,
            use_container_width=True,
        )

    else:

        st.info(
            "At least two pollutant series with sufficient "
            "overlapping observations are required."
        )

else:

    st.info(
        "Not enough overlapping observations to calculate correlation."
    )


st.divider()

st.caption(
    "AeroPulse AI | Exploratory analysis of real OpenAQ data. "
    "Outlier flags indicate values for investigation, not confirmed "
    "measurement errors."
)
