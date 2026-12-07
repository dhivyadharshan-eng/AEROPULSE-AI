
import os
import streamlit as st
import pandas as pd

from modules.openaq_client import OpenAQClient, OpenAQError
from modules.openaq_storage import (
    initialize_openaq_database,
    save_observations,
    load_observations,
    get_observation_count
)

st.set_page_config(
    page_title="Real Air Quality | AEROPULSE AI",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 Real-World Air Quality Monitoring")
st.caption(
    "Environmental observations collected through OpenAQ API v3. "
    "These are real API observations, not simulated sensor readings."
)

initialize_openaq_database()

api_key = st.secrets.get("OPENAQ_API_KEY", "")

if not api_key:
    try:
        api_key = st.secrets.get("OPENAQ_API_KEY", "")
    except Exception:
        api_key = ""

if not api_key:
    st.error(
        "OpenAQ API key is missing. "
        "Please configure OPENAQ_API_KEY."
    )
    st.stop()

if not api_key:
    st.error(
        "OpenAQ API key not configured. "
        "Add OPENAQ_API_KEY to Streamlit secrets."
    )
    st.stop()

with st.sidebar:
    st.subheader("Monitoring Area")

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
        min_value=1,
        max_value=25,
        value=10
    )

    days = st.selectbox(
        "Observation history",
        [1, 3, 7, 14, 30],
        index=2
    )

    fetch_button = st.button(
        "Fetch Real API Data",
        type="primary",
        use_container_width=True
    )

if fetch_button:
    try:
        client = OpenAQClient(api_key)

        with st.spinner("Discovering stations and fetching measurements..."):
            records = client.collect_area(
                latitude=latitude,
                longitude=longitude,
                radius=radius * 1000,
                days=days,
                max_locations=20,
                max_sensors=30
            )

            inserted = save_observations(records)

        st.success(
            f"Collection completed! Retrieved {len(records)} "
            f"measurements; saved {inserted} new records."
        )

    except OpenAQError as error:
        st.error(str(error))

    except Exception as error:
        st.error(f"Unexpected collection error: {error}")

df = load_observations()

if df.empty:
    st.info(
        "No API observations stored yet. "
        "Choose a monitoring area and fetch data."
    )
    st.stop()

df["datetime_utc"] = pd.to_datetime(
    df["datetime_utc"], errors="coerce", utc=True
)

df = df.dropna(subset=["datetime_utc", "value"])

col1, col2, col3 = st.columns(3)

col1.metric("Stored API Observations", f"{len(df):,}")
col2.metric("Monitoring Stations", df["location_id"].nunique())
col3.metric("Pollutants", df["parameter"].nunique())

st.divider()

st.subheader("Pollutant Analysis")

parameters = sorted(df["parameter"].dropna().unique())

selected_parameter = st.selectbox(
    "Select pollutant",
    parameters
)

filtered = df[
    df["parameter"] == selected_parameter
].copy()

filtered = filtered.sort_values("datetime_utc")

unit = filtered["unit"].dropna()
unit_label = unit.iloc[0] if not unit.empty else "reported unit"

st.markdown(
    f"### {selected_parameter.upper()} concentration over time"
)

st.caption(
    f"Each point represents a stored OpenAQ observation. "
    f"Measurement unit: {unit_label}. "
    "Different stations may have different reporting frequencies."
)

chart_data = filtered.set_index("datetime_utc")["value"]

st.line_chart(
    chart_data,
    y_label=f"Concentration ({unit_label})",
    x_label="Observation time (UTC)"
)

st.subheader("Station Details")

stations = (
    df.groupby(["location_id", "location_name", "locality"])
    .agg(
        measurements=("id", "count"),
        last_observation=("datetime_utc", "max")
    )
    .reset_index()
)

st.dataframe(
    stations,
    use_container_width=True,
    hide_index=True
)

st.subheader("Raw API Observations")

st.dataframe(
    df.sort_values("datetime_utc", ascending=False),
    use_container_width=True,
    hide_index=True
)

st.caption(
    "Data source: OpenAQ API v3. "
    "All timestamps are stored in UTC. "
    "This page displays API data independently of virtual IoT data."
)
