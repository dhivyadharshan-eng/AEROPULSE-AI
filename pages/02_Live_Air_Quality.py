"""
AEROPULSE AI
Phase 6A — Unified Live Air Quality Section

Combines:
1. Real-world OpenAQ monitoring
2. Geographic station analysis
3. Pollutant trends
4. Monitoring station information
5. Collection history
"""

import os
import streamlit as st
from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe
import pandas as pd
import plotly.express as px

from dotenv import load_dotenv

from modules.openaq_collector import run_collection
from modules.openaq_storage import (
    initialize_openaq_database,
    load_observations,
    get_observation_count,
    get_collection_logs,
)

load_dotenv()

st.set_page_config(
    page_title="Live Air Quality | AEROPULSE AI",
    page_icon="🌍",
    layout="wide",
)

# ==========================================================
# HEADER
# ==========================================================

st.title("🌍 Live Air Quality")

st.caption(
    "Monitor real-world air-quality observations and explore "
    "OpenAQ monitoring stations."
)

initialize_openaq_database()

# ==========================================================
# SIDEBAR CONFIGURATION
# ==========================================================

with st.sidebar:

    st.subheader("Monitoring Configuration")

    latitude = st.number_input(
        "Latitude",
        value=13.0827,
        format="%.4f",
    )

    longitude = st.number_input(
        "Longitude",
        value=80.2707,
        format="%.4f",
    )

    radius = st.slider(
        "Search radius (km)",
        1,
        25,
        10,
    )

    days = st.selectbox(
        "Historical period",
        [1, 3, 7, 14, 30],
        index=2,
    )

    fetch_now = st.button(
        "🔄 Fetch Latest Data",
        type="primary",
        use_container_width=True,
    )

# ==========================================================
# DATA COLLECTION
# ==========================================================

api_key = os.getenv("OPENAQ_API_KEY", "")

if not api_key:
    st.error(
        "OpenAQ API key is not configured. "
        "Please configure OPENAQ_API_KEY in your environment."
    )
    st.stop()

# Collection is user-triggered so opening the page never waits on remote API
# calls. Existing observations render immediately from the local database.
if fetch_now:
    try:
        with st.spinner(
            "Collecting OpenAQ observations (bounded parallel requests)..."
        ):
            result = run_collection(
                api_key,
                latitude,
                longitude,
                radius,
                days,
            )

        st.session_state["openaq_last_result"] = result
        if result.get("status") == "PARTIAL":
            st.warning(
                "OpenAQ collection completed partially. Some location or sensor "
                "requests failed; successfully retrieved observations were saved. "
                f"Failed locations: {result.get('failed_locations', 0)}, "
                f"failed sensors: {result.get('failed_sensors', 0)}."
            )
        else:
            st.success("OpenAQ collection completed successfully.")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Measurements Received", f"{result['received']:,}")
        col2.metric("New Records Saved", f"{result['inserted']:,}")
        col3.metric("Duplicates Ignored", f"{result['duplicates']:,}")
        col4.metric("Locations Found", result["locations"])
    except Exception as error:
        st.error(f"OpenAQ collection failed: {error}")
        st.info(
            "Previously stored observations are preserved. "
            "You can retry using Fetch Latest Data."
        )
else:
    st.caption(
        "Stored observations load without contacting OpenAQ. "
        "Use Fetch Latest Data when you want to refresh the database."
    )

# ==========================================================
# LOAD STORED OBSERVATIONS
# ==========================================================

@st.cache_data(ttl=60)
def load_air_quality_data():

    frame = load_observations()

    if frame is None or frame.empty:
        return pd.DataFrame()

    frame = frame.copy()

    frame["timestamp"] = pd.to_datetime(
        frame["timestamp"],
        errors="coerce",
        utc=True,
    )

    frame["value"] = pd.to_numeric(
        frame["value"],
        errors="coerce",
    )

    frame["latitude"] = pd.to_numeric(
        frame["latitude"],
        errors="coerce",
    )

    frame["longitude"] = pd.to_numeric(
        frame["longitude"],
        errors="coerce",
    )

    frame = frame.dropna(
        subset=["timestamp", "value", "pollutant"]
    )

    return frame


try:

    with st.spinner("Loading stored monitoring observations..."):
        df = load_air_quality_data()

except Exception as error:

    st.error(f"Unable to load monitoring data: {error}")
    st.stop()


if df.empty:

    st.warning(
        "No OpenAQ observations are currently stored. "
        "Try fetching the latest data."
    )

    st.stop()

# ==========================================================
# SUMMARY
# ==========================================================

st.divider()

st.subheader("Monitoring Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Total Observations",
    f"{get_observation_count():,}",
)

c2.metric(
    "Monitoring Locations",
    f"{df['location_id'].nunique():,}",
)

c3.metric(
    "Monitoring Sensors",
    f"{df['sensor_id'].nunique():,}",
)

c4.metric(
    "Pollutants Monitored",
    f"{df['pollutant'].nunique():,}",
)

latest_observation = df["timestamp"].max()

st.caption(
    f"Latest observation: {latest_observation}"
)

# ==========================================================
# INTERNAL NAVIGATION
# ==========================================================

tab1, tab2, tab3, tab4 = st.tabs(
    [
        "📡 Monitoring",
        "🗺️ Geographic Map",
        "📈 Pollutant Trends",
        "📋 Stations & History",
    ]
)

# ==========================================================
# TAB 1 — MONITORING
# ==========================================================

with tab1:

    st.subheader("Real-World Air Quality Observations")

    st.write(
        "Measurements collected from actual monitoring stations "
        "through OpenAQ API v3."
    )

    latest_data = df.sort_values(
        "timestamp",
        ascending=False,
    )

    display_dataframe(
        latest_data.head(100),
        use_container_width=True,
        hide_index=True,
    )

    st.caption(
        "Showing the latest 100 observations. "
        "The complete dataset remains stored in the database."
    )

    st.download_button(
        "⬇️ Download OpenAQ Observations",
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name="aeropulse_openaq_observations.csv",
        mime="text/csv",
    )

# ==========================================================
# TAB 2 — GEOGRAPHIC MAP
# ==========================================================

with tab2:

    st.subheader("Monitoring Station Map")

    st.caption(
        "Explore real OpenAQ monitoring locations with valid "
        "geographic coordinates."
    )

    map_data = df.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    map_data = map_data[
        map_data["latitude"].between(6, 38)
        & map_data["longitude"].between(68, 98)
    ]

    if map_data.empty:

        st.warning(
            "No valid monitoring station coordinates are available "
            "within the India map area."
        )

    else:

        pollutants = sorted(
            map_data["pollutant"].dropna().astype(str).unique()
        )

        selected_pollutant = st.selectbox(
            "Select pollutant",
            pollutants,
            key="live_map_pollutant",
        )

        pollutant_data = map_data[
            map_data["pollutant"].astype(str)
            == selected_pollutant
        ].copy()

        units = sorted(
            pollutant_data["unit"].dropna().astype(str).unique()
        )

        if not units:

            st.warning("No measurement units are available.")

        else:

            selected_unit = st.selectbox(
                "Measurement unit",
                units,
                key="live_map_unit",
            )

            filtered = pollutant_data[
                pollutant_data["unit"].astype(str)
                == selected_unit
            ].copy()

            period = st.selectbox(
                "Observation period",
                [
                    "All available observations",
                    "Last 7 days",
                    "Last 30 days",
                    "Last 90 days",
                ],
                key="live_map_period",
            )

            period_days = {
                "All available observations": None,
                "Last 7 days": 7,
                "Last 30 days": 30,
                "Last 90 days": 90,
            }[period]

            if period_days is not None:

                cutoff = (
                    pd.Timestamp.now(tz="UTC")
                    - pd.Timedelta(days=period_days)
                )

                filtered = filtered[
                    filtered["timestamp"] >= cutoff
                ]

            if filtered.empty:

                st.warning(
                    "No observations match the selected filters."
                )

            else:

                station_summary = (
                    filtered.groupby(
                        ["location_id", "station", "city"],
                        dropna=False,
                    )
                    .agg(
                        average_value=("value", "mean"),
                        maximum_value=("value", "max"),
                        minimum_value=("value", "min"),
                        observations=("value", "size"),
                        latest_observation=("timestamp", "max"),
                        latitude=("latitude", "last"),
                        longitude=("longitude", "last"),
                    )
                    .reset_index()
                )

                station_summary = station_summary.dropna(
                    subset=[
                        "latitude",
                        "longitude",
                        "average_value",
                    ]
                )

                if station_summary.empty:

                    st.warning(
                        "No stations have valid coordinates."
                    )

                else:

                    st.write(
                        "Each marker represents a real monitoring "
                        "location. Marker colour represents the "
                        "average measured concentration."
                    )

                    map_figure = px.scatter_map(
                        station_summary,
                        lat="latitude",
                        lon="longitude",
                        color="average_value",
                        size="observations",
                        size_max=22,
                        hover_name="station",
                        hover_data={
                            "city": True,
                            "location_id": True,
                            "average_value": ":.3f",
                            "maximum_value": ":.3f",
                            "minimum_value": ":.3f",
                            "observations": True,
                            "latest_observation": True,
                            "latitude": False,
                            "longitude": False,
                        },
                        color_continuous_scale="YlOrRd",
                        zoom=3.5,
                        center={
                            "lat": 22.5,
                            "lon": 82.0,
                        },
                        height=600,
                        map_style="open-street-map",
                        labels={
                            "average_value": (
                                f"Average ({selected_unit})"
                            ),
                            "observations": "Observations",
                        },
                    )

                    map_figure.update_layout(
                        margin={
                            "r": 0,
                            "t": 10,
                            "l": 0,
                            "b": 0,
                        }
                    )

                    render_plotly_chart(
                        map_figure,
                        use_container_width=True,
                    )

                    st.download_button(
                        "⬇️ Download Station Summary",
                        data=station_summary.to_csv(
                            index=False
                        ).encode("utf-8-sig"),
                        file_name="aeropulse_station_summary.csv",
                        mime="text/csv",
                    )

                    st.caption(
                        "Map colours represent measured pollutant "
                        "concentrations, not official AQI categories. "
                        "No AQI values are invented or inferred."
                    )

# ==========================================================
# TAB 3 — POLLUTANT TRENDS
# ==========================================================

with tab3:

    st.subheader("Pollutant Trends")

    parameters = sorted(
        df["pollutant"].dropna().astype(str).unique()
    )

    selected = st.selectbox(
        "Select pollutant",
        parameters,
        key="live_trend_pollutant",
    )

    trend_data = df[
        df["pollutant"].astype(str) == selected
    ].copy()

    trend_data = trend_data.sort_values("timestamp")

    if trend_data.empty:

        st.info("No trend data is available.")

    else:

        # Aggregate to daily station means for a lightweight visualization.
        # Raw OpenAQ measurements are preserved and remain downloadable.
        trend_plot = (
            trend_data.groupby(
                ["station", "unit", pd.Grouper(key="timestamp", freq="D")],
                dropna=False,
            )["value"]
            .mean()
            .reset_index()
        )

        fig = px.line(
            trend_plot,
            x="timestamp",
            y="value",
            color="station",
            line_dash="unit",
            title=f"{selected.upper()} — Daily Mean of Actual Measurements",
            labels={
                "timestamp": "Observation date (UTC)",
                "value": "Daily mean measured value (reported unit)",
                "station": "Monitoring station",
                "unit": "Measurement unit",
            },
        )

        fig.update_layout(
            hovermode="x unified",
        )

        render_plotly_chart(
            fig,
            use_container_width=True,
        )

        st.caption(
            "The chart displays daily means to reduce rendering time. "
            "Raw OpenAQ observations are unchanged and remain stored in the database. "
            "Measurements from different sensors may use different units."
        )

# ==========================================================
# TAB 4 — STATIONS AND COLLECTION HISTORY
# ==========================================================

with tab4:

    st.subheader("Monitoring Stations")

    stations = (
        df.groupby(
            ["location_id", "station", "city"],
            dropna=False,
        )
        .agg(
            measurements=("value", "count"),
            latest_observation=("timestamp", "max"),
        )
        .reset_index()
    )

    display_dataframe(
        stations,
        use_container_width=True,
        hide_index=True,
    )

    st.divider()

    st.subheader("Collection History")

    logs = get_collection_logs()

    if logs is not None and not logs.empty:

        display_dataframe(
            logs,
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.info("No collection history is available.")

# ==========================================================
# FOOTER
# ==========================================================

st.divider()

st.caption(
    "AEROPULSE AI | Live Air Quality | "
    "Data source: OpenAQ API v3"
)
