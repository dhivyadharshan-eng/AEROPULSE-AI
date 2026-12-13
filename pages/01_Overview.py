"""
AEROPULSE AI
Phase 6A - Overview Dashboard
"""

import streamlit as st
from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe
import pandas as pd
import plotly.express as px

from modules.openaq_storage import load_observations


# ==========================================================
# PAGE HEADER
# ==========================================================

st.title("🌿 Environmental Intelligence Dashboard")

st.caption(
    "Understand real-world air quality through "
    "monitoring data and environmental analytics."
)

st.divider()


# ==========================================================
# LOAD REAL OPENAQ DATA
# ==========================================================

@st.cache_data(ttl=60)
def get_dashboard_data():

    data = load_observations()

    if data is None or data.empty:
        return pd.DataFrame()

    data = data.copy()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        errors="coerce",
        utc=True,
    )

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce",
    )

    data = data.dropna(
        subset=["timestamp", "value", "pollutant"]
    )

    return data


try:

    with st.spinner("Loading environmental observations..."):

        df = get_dashboard_data()

except Exception as error:

    st.error(
        f"Unable to load monitoring data: {error}"
    )

    st.stop()


# ==========================================================
# EMPTY DATA HANDLING
# ==========================================================

if df.empty:

    st.info(
        "No OpenAQ observations are available yet. "
        "Visit Live Air Quality to collect monitoring data."
    )

    st.stop()


# ==========================================================
# SUMMARY METRICS
# ==========================================================

total_observations = len(df)

total_stations = df["station"].nunique()

total_pollutants = df["pollutant"].nunique()

last_updated = df["timestamp"].max()


st.subheader("Air Quality Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Total Observations",
    f"{total_observations:,}",
)

col2.metric(
    "Monitoring Stations",
    f"{total_stations:,}",
)

col3.metric(
    "Pollutants Monitored",
    f"{total_pollutants:,}",
)

col4.metric(
    "Latest Observation",
    last_updated.strftime("%d %b %Y"),
)


st.caption(
    "Metrics represent available OpenAQ records. "
    "They are not an official real-time AQI measurement."
)

st.divider()


# ==========================================================
# POLLUTANT DISTRIBUTION
# ==========================================================

st.subheader("Pollutant Monitoring")

pollutant_counts = (
    df.groupby("pollutant")
    .size()
    .reset_index(name="observations")
    .sort_values("observations", ascending=False)
)


col1, col2 = st.columns(2)


with col1:

    figure = px.bar(
        pollutant_counts,
        x="pollutant",
        y="observations",
        color="pollutant",
        title="Observations by Pollutant",
        labels={
            "pollutant": "Pollutant",
            "observations": "Number of observations",
        },
    )

    figure.update_layout(
        template="plotly_white",
        showlegend=False,
    )

    render_plotly_chart(
        figure,
        use_container_width=True,
    )


with col2:

    figure = px.pie(
        pollutant_counts,
        names="pollutant",
        values="observations",
        title="Pollutant Distribution",
        hole=0.55,
    )

    figure.update_layout(
        template="plotly_white",
    )

    render_plotly_chart(
        figure,
        use_container_width=True,
    )


st.divider()


# ==========================================================
# OBSERVATION TREND
# ==========================================================

st.subheader("Recent Monitoring Activity")

daily = (
    df.set_index("timestamp")
    .resample("D")
    .size()
    .reset_index(name="observations")
)


figure = px.area(
    daily,
    x="timestamp",
    y="observations",
    title="Daily Observation Collection",
    labels={
        "timestamp": "Date",
        "observations": "Observations",
    },
)

figure.update_layout(
    template="plotly_white",
)

render_plotly_chart(
    figure,
    use_container_width=True,
)


st.divider()


# ==========================================================
# RECENT OBSERVATIONS
# ==========================================================

with st.expander("View Recent Monitoring Records"):

    recent = df.sort_values(
        "timestamp",
        ascending=False,
    ).head(20)

    display_dataframe(
        recent,
        use_container_width=True,
        hide_index=True,
    )


st.caption(
    "Data source: OpenAQ API v3 | "
    "Only stored real-world observations are displayed."
)
