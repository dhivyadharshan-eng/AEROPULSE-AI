
import os
import streamlit as st
import pandas as pd
import plotly.express as px

from dotenv import load_dotenv

from modules.openaq_collector import run_collection
from modules.openaq_storage import (
    initialize_openaq_database,
    load_observations,
    get_observation_count,
    get_collection_logs
)

load_dotenv()

st.set_page_config(
    page_title="Real Air Quality | AEROPULSE AI",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 Real-World Air Quality Monitoring")

st.caption(
    "Live environmental observations collected through OpenAQ API v3."
)

initialize_openaq_database()

api_key = os.getenv("OPENAQ_API_KEY", "")

if not api_key:
    st.error("Configure OPENAQ_API_KEY in your environment.")
    st.stop()

with st.sidebar:

    st.subheader("Monitoring Configuration")

    latitude = st.number_input(
        "Latitude",
        value=13.0827,
        format="%.4f"
    )

    longitude = st.number_input(
        "Longitude",
        value=80.2707,
        format="%.4f"
    )

    radius = st.slider(
        "Search radius (km)",
        1, 25, 10
    )

    days = st.selectbox(
        "Historical period",
        [1, 3, 7, 14, 30],
        index=2
    )

    fetch = st.button(
        "Fetch Real API Data",
        type="primary",
        use_container_width=True
    )

if fetch:

    try:

        with st.spinner(
            "Collecting real-world air-quality observations..."
        ):

            result = run_collection(
                api_key,
                latitude,
                longitude,
                radius,
                days
            )

        st.success("Collection completed.")

        st.json(result)

    except Exception as exc:

        st.error(f"Collection failed: {exc}")

df = load_observations()

if df.empty:

    st.info(
        "No OpenAQ observations stored. "
        "Fetch data to begin monitoring."
    )

    st.stop()

df["timestamp"] = pd.to_datetime(
    df["timestamp"],
    errors="coerce",
    utc=True
)

df["value"] = pd.to_numeric(
    df["value"],
    errors="coerce"
)

df = df.dropna(
    subset=["timestamp", "value"]
)

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Total Observations",
    f"{get_observation_count():,}"
)

c2.metric(
    "Monitoring Stations",
    df["location_id"].nunique()
)

c3.metric(
    "Sensors",
    df["sensor_id"].nunique()
)

c4.metric(
    "Pollutants",
    df["pollutant"].nunique()
)

st.divider()

st.subheader("Pollutant Trends")

parameters = sorted(
    df["pollutant"].dropna().unique()
)

selected = st.selectbox(
    "Select pollutant",
    parameters
)

filtered = df[
    df["pollutant"] == selected
].copy()

filtered = filtered.sort_values("timestamp")

fig = px.scatter(
    filtered,
    x="timestamp",
    y="value",
    color="station",
    hover_data=["sensor_id", "unit", "city"],
    title=f"{selected.upper()} – Actual OpenAQ Measurements",
    labels={
        "timestamp": "Observation time (UTC)",
        "value": "Measured value",
        "station": "Monitoring station"
    }
)

fig.update_layout(
    template="plotly_white",
    hovermode="x unified"
)

st.plotly_chart(
    fig,
    use_container_width=True
)

st.caption(
    "Points represent individual measurements. "
    "Different stations and sensors may have different "
    "sampling intervals and units."
)

st.subheader("Monitoring Stations")

stations = (
    df.groupby(
        ["location_id", "station", "city"],
        dropna=False
    )
    .agg(
        measurements=("value", "count"),
        latest_observation=("timestamp", "max")
    )
    .reset_index()
)

st.dataframe(
    stations,
    use_container_width=True,
    hide_index=True
)

st.subheader("Collection History")

logs = get_collection_logs()

if not logs.empty:
    st.dataframe(
        logs,
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("No collection history available.")

st.subheader("Raw API Observations")

st.dataframe(
    df,
    use_container_width=True,
    hide_index=True
)

st.download_button(
    "Download OpenAQ observations",
    df.to_csv(index=False),
    file_name="aeropulse_openaq_data.csv",
    mime="text/csv"
)
