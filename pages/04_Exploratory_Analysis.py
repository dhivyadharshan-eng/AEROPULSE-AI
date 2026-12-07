
import streamlit as st
import plotly.express as px

from modules.data_cleaning import clean_openaq_data

from modules.eda import (
    pollutant_summary,
    station_comparison,
    daily_pollutant_trend,
    pollutant_correlation
)

st.set_page_config(
    page_title="Exploratory Analysis",
    page_icon="📊",
    layout="wide"
)

st.title("📊 Exploratory Data Analysis")

df, report = clean_openaq_data()

if df.empty:
    st.warning("Collect and validate OpenAQ data first.")
    st.stop()

st.caption(
    f"Analyzing {len(df):,} validated OpenAQ observations."
)

st.subheader("Pollutant Statistics")

summary = pollutant_summary(df)

st.dataframe(
    summary,
    use_container_width=True,
    hide_index=True
)

st.divider()

st.subheader("Pollutant Distribution")

fig = px.box(
    df,
    x="pollutant",
    y="value",
    color="pollutant",
    title="Distribution of Measured Pollutant Values",
    labels={
        "pollutant": "Pollutant",
        "value": "Measured value"
    }
)

st.plotly_chart(fig, use_container_width=True)

st.caption(
    "Box plots show the median, interquartile range and potential outliers. "
    "Compare only observations with compatible units."
)

st.divider()

st.subheader("Daily Pollution Trends")

trend = daily_pollutant_trend(df)

fig = px.line(
    trend,
    x="date",
    y="value",
    color="pollutant",
    markers=True,
    title="Daily Average Pollutant Measurements"
)

st.plotly_chart(fig, use_container_width=True)

st.divider()

st.subheader("Monitoring Station Comparison")

comparison = station_comparison(df)

st.dataframe(
    comparison,
    use_container_width=True,
    hide_index=True
)

st.divider()

st.subheader("Pollutant Correlation")

correlation = pollutant_correlation(df)

if not correlation.empty:

    fig = px.imshow(
        correlation,
        text_auto=True,
        color_continuous_scale="RdBu_r",
        zmin=-1,
        zmax=1,
        title="Pollutant Correlation Matrix"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.caption(
        "Correlation indicates association, not causation. "
        "Only measurements aligned to compatible time intervals "
        "should be used for meaningful cross-pollutant correlations."
    )
