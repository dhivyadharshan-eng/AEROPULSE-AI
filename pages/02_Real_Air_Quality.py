
import os
import streamlit as st
from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe
import pandas as pd
import plotly.express as px

from datetime import datetime, timezone, timedelta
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
    "Live environmental observations collected through OpenAQ API v3. "
    "New observations are automatically collected and stored."
)

# --------------------------------------------------
# 1. INITIALIZE DATABASE
# --------------------------------------------------

initialize_openaq_database()

api_key = os.getenv("OPENAQ_API_KEY", "")

if not api_key:
    st.error("Configure OPENAQ_API_KEY in your environment.")
    st.stop()

# --------------------------------------------------
# 2. MONITORING CONFIGURATION
# --------------------------------------------------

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

    st.divider()

    fetch_now = st.button(
        "🔄 Fetch Now",
        type="primary",
        use_container_width=True
    )

    st.caption(
        "Automatic collection runs when this page is opened, "
        "subject to a 10-minute session cooldown."
    )

# --------------------------------------------------
# 3. AUTOMATIC DATA COLLECTION
# --------------------------------------------------

COOLDOWN_MINUTES = 10

now = datetime.now(timezone.utc)

last_attempt = st.session_state.get(
    "openaq_last_attempt"
)

should_auto_fetch = (
    last_attempt is None
    or now - last_attempt >= timedelta(
        minutes=COOLDOWN_MINUTES
    )
)

should_fetch = fetch_now or should_auto_fetch

if should_fetch:

    # Save attempt time before collection to prevent
    # repeated API calls during Streamlit reruns.
    st.session_state["openaq_last_attempt"] = now

    try:

        with st.spinner(
            "Fetching the latest real-world air-quality observations..."
        ):

            result = run_collection(
                api_key,
                latitude,
                longitude,
                radius,
                days
            )

        st.success(
            "OpenAQ collection completed successfully!"
        )

        st.subheader("Latest Collection Results")

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Measurements Received",
            f"{result['received']:,}"
        )

        c2.metric(
            "New Records Saved",
            f"{result['inserted']:,}"
        )

        c3.metric(
            "Duplicates Ignored",
            f"{result['duplicates']:,}"
        )

        c4.metric(
            "Locations Found",
            result["locations"]
        )

        st.session_state["openaq_last_result"] = result

    except Exception as exc:

        st.error(
            f"OpenAQ collection failed: {exc}"
        )

        st.info(
            "Previously stored observations are preserved. "
            "You can retry using Fetch Now."
        )

elif last_attempt is not None:

    remaining = max(
        0,
        int(
            COOLDOWN_MINUTES -
            (now - last_attempt).total_seconds() / 60
        )
    )

    st.info(
        f"Automatic collection is in cooldown. "
        f"Approximately {remaining} minute(s) remaining. "
        "Use Fetch Now to collect immediately."
    )

# --------------------------------------------------
# 4. LOAD ALL STORED OBSERVATIONS
# --------------------------------------------------

df = load_observations()

if df.empty:

    st.warning(
        "No OpenAQ observations are currently stored."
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

# --------------------------------------------------
# 5. DATABASE SUMMARY
# --------------------------------------------------

st.divider()

st.subheader("📊 Accumulated Air Quality Database")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Total Stored Observations",
    f"{get_observation_count():,}"
)

c2.metric(
    "Monitoring Locations",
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

# --------------------------------------------------
# 6. LATEST OBSERVATION INFORMATION
# --------------------------------------------------

latest_observation = df["timestamp"].max()

st.caption(
    f"Latest observation timestamp (UTC): "
    f"{latest_observation}"
)

st.caption(
    f"Dashboard updated: "
    f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"
)

# --------------------------------------------------
# 7. POLLUTANT TRENDS
# --------------------------------------------------

st.divider()

st.subheader("📈 Pollutant Trends")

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

filtered = filtered.sort_values(
    "timestamp"
)

fig = px.scatter(
    filtered,
    x="timestamp",
    y="value",
    color="station",
    hover_data=[
        "sensor_id",
        "unit",
        "city"
    ],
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

render_plotly_chart(
    fig,
    use_container_width=True
)

st.caption(
    "Each point represents an individual air-quality measurement. "
    "Different stations and sensors may have different sampling "
    "intervals and measurement units."
)

# --------------------------------------------------
# 8. MONITORING STATIONS
# --------------------------------------------------

st.subheader("📍 Monitoring Stations")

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

display_dataframe(
    stations,
    use_container_width=True,
    hide_index=True
)

# --------------------------------------------------
# 9. COLLECTION HISTORY
# --------------------------------------------------

st.subheader("🕒 Collection History")

logs = get_collection_logs()

if not logs.empty:

    display_dataframe(
        logs,
        use_container_width=True,
        hide_index=True
    )

else:

    st.info(
        "No collection history available."
    )

# --------------------------------------------------
# 10. RAW OBSERVATIONS
# --------------------------------------------------

st.subheader("🗃️ All Stored OpenAQ Observations")

st.caption(
    "This table contains accumulated observations, "
    "including records from previous collection sessions."
)

display_dataframe(
    df.sort_values(
        "timestamp",
        ascending=False
    ),
    use_container_width=True,
    hide_index=True
)

# --------------------------------------------------
# 11. DOWNLOAD DATA
# --------------------------------------------------

st.download_button(
    "⬇️ Download All OpenAQ Observations",
    df.to_csv(index=False),
    file_name="aeropulse_openaq_data.csv",
    mime="text/csv"
)
