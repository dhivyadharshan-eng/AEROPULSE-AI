
"""Geographic analysis of real OpenAQ observations only."""

import pandas as pd
import plotly.express as px
import streamlit as st

from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe
from modules.openaq_storage import load_observations

st.set_page_config(
    page_title="Geographic Analysis | AEROPULSE AI",
    page_icon="🗺️",
    layout="wide",
)

st.title("🗺️ Geographic Pollution Analysis")
st.caption("Explore real OpenAQ monitoring locations and compare measured pollutant concentrations.")

st.info(
    "This page uses only real observations collected from OpenAQ API v3. "
    "Historical CSV uploads, virtual IoT readings, and AI predictions are excluded."
)


@st.cache_data(ttl=300)
def load_geographic_data():
    frame = load_observations()

    if frame.empty:
        return frame

    frame = frame.copy()
    frame["timestamp"] = pd.to_datetime(
        frame["timestamp"], errors="coerce", utc=True
    )
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame["latitude"] = pd.to_numeric(frame["latitude"], errors="coerce")
    frame["longitude"] = pd.to_numeric(frame["longitude"], errors="coerce")

    frame = frame.dropna(
        subset=["timestamp", "value", "pollutant", "station"]
    )

    frame = frame[
        frame["latitude"].between(-90, 90)
        & frame["longitude"].between(-180, 180)
    ]

    frame["unit"] = frame["unit"].fillna("unit not reported").astype(str)
    frame["city"] = frame["city"].fillna("Not reported")

    return frame


try:
    with st.spinner("Loading OpenAQ observations and station coordinates..."):
        data = load_geographic_data()
except Exception as error:
    st.error(f"Unable to load geographic data: {error}")
    st.stop()


if data.empty:
    st.warning(
        "No OpenAQ observations with valid coordinates are available. "
        "Collect real observations from the Real Air Quality page first."
    )
    st.stop()


# Data coverage
st.subheader("Geographic Data Coverage")

a, b, c, d = st.columns(4)
a.metric("Mapped locations", f"{data['location_id'].nunique():,}")
b.metric("Stations", f"{data['station'].nunique():,}")
c.metric("Pollutants", f"{data['pollutant'].nunique():,}")
d.metric("Mapped observations", f"{len(data):,}")

st.caption(
    f"Observation period: {data['timestamp'].min():%Y-%m-%d} to "
    f"{data['timestamp'].max():%Y-%m-%d} UTC."
)


# Filters
st.divider()
st.subheader("Map Filters")

f1, f2, f3 = st.columns(3)

pollutants = sorted(data["pollutant"].dropna().astype(str).unique())

selected_pollutant = f1.selectbox(
    "Pollutant",
    pollutants,
    format_func=lambda value: value.upper(),
)

pollutant_data = data[
    data["pollutant"].astype(str) == selected_pollutant
].copy()

units = sorted(pollutant_data["unit"].unique())

selected_unit = f2.selectbox("Measurement unit", units)

period_options = {
    "All available observations": None,
    "Last 7 days": 7,
    "Last 30 days": 30,
    "Last 90 days": 90,
}

selected_period = f3.selectbox(
    "Observation period",
    list(period_options.keys()),
)

filtered = pollutant_data[
    pollutant_data["unit"] == selected_unit
].copy()

days = period_options[selected_period]

if days is not None:
    cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days)
    filtered = filtered[filtered["timestamp"] >= cutoff]

if filtered.empty:
    st.warning("No observations match the selected filters.")
    st.stop()


# Station aggregation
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
    )
    .reset_index()
)

coordinates = (
    filtered.sort_values("timestamp")
    .groupby("location_id", as_index=False)
    .tail(1)[
        ["location_id", "latitude", "longitude"]
    ]
)

station_summary = station_summary.merge(
    coordinates,
    on="location_id",
    how="inner",
)

station_summary = station_summary.dropna(
    subset=["latitude", "longitude", "average_value"]
)

if station_summary.empty:
    st.warning(
        "No stations have valid coordinates for this pollutant and unit."
    )
    st.stop()


# Relative hotspot calculation
hotspot_cutoff = station_summary["average_value"].quantile(0.80)

station_summary["relative_hotspot"] = (
    station_summary["average_value"] >= hotspot_cutoff
)

station_summary["map_status"] = station_summary[
    "relative_hotspot"
].map({
    True: "Relative hotspot (top 20%)",
    False: "Other mapped station",
})


# Interactive map
st.divider()
st.subheader(f"Monitoring Station Map — {selected_pollutant.upper()}")

st.write(
    "Each marker represents a monitoring location. Colour represents "
    "average measured concentration. Marker size represents observation count."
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
        "map_status": True,
        "latitude": False,
        "longitude": False,
    },
    color_continuous_scale="YlOrRd",
    zoom=4,
    height=620,
    map_style="open-street-map",
    labels={
        "average_value": f"Average ({selected_unit})",
        "observations": "Observation count",
        "latest_observation": "Latest observation (UTC)",
    },
)

map_figure.update_layout(
    margin={"r": 0, "t": 15, "l": 0, "b": 0},
)

render_plotly_chart(
    map_figure,
    use_container_width=True,
)


st.caption(
    "Stations without valid coordinates are excluded from the map, "
    "but their database observations are not deleted."
)


# Hotspots
st.divider()
st.subheader("Relative Pollution Hotspots")

st.write(
    "A relative hotspot is a station whose average is at or above the "
    "80th percentile of the currently filtered stations. This is not an "
    "official AQI category or health warning."
)

st.metric(
    "Relative hotspot threshold",
    f"{hotspot_cutoff:.3f} {selected_unit}",
)

hotspots = station_summary[
    station_summary["relative_hotspot"]
].sort_values("average_value", ascending=False)

display_dataframe(
    hotspots,
    use_container_width=True,
    hide_index=True,
)


# Station comparison
st.divider()
st.subheader("Station Comparison")

comparison = station_summary.sort_values(
    "average_value",
    ascending=False,
)

comparison_figure = px.bar(
    comparison,
    x="station",
    y="average_value",
    color="relative_hotspot",
    hover_data=[
        "city",
        "maximum_value",
        "observations",
        "latest_observation",
    ],
    labels={
        "station": "Monitoring station",
        "average_value": f"Average concentration ({selected_unit})",
        "relative_hotspot": "Relative hotspot",
    },
    title=f"Average {selected_pollutant.upper()} by Monitoring Station",
    color_discrete_map={
        True: "#D94801",
        False: "#4C78A8",
    },
)

comparison_figure.update_layout(
    template="plotly_white",
    xaxis_title="Monitoring station",
    yaxis_title=f"Average concentration ({selected_unit})",
    xaxis_tickangle=-35,
)

render_plotly_chart(comparison_figure, use_container_width=True)


# CSV downloads
st.divider()
st.subheader("Download Geographic Analysis")

st.download_button(
    "Download Station Geographic Summary",
    data=station_summary.to_csv(index=False).encode("utf-8-sig"),
    file_name="aeropulse_geographic_station_summary.csv",
    mime="text/csv",
    type="primary",
)

st.download_button(
    "Download Filtered OpenAQ Observations",
    data=filtered.to_csv(index=False).encode("utf-8-sig"),
    file_name="aeropulse_geographic_openaq_observations.csv",
    mime="text/csv",
)

with st.expander("How this geographic analysis works"):
    st.markdown(
        """
        - **Source:** Real observations collected from OpenAQ API v3.
        - **Map value:** Average concentration at each station.
        - **Hotspot rule:** Top 20% of station averages in the filtered data.
        - **Coordinates:** Latitude and longitude stored with observations.
        - **Missing coordinates:** Excluded from the map, not deleted.
        - **Comparability:** Stations are compared for the same pollutant,
          unit, and observation period.
        """
    )

st.caption(
    "AEROPULSE AI | Geographic analysis of real OpenAQ measurements. "
    "Relative hotspots are analytical rankings, not official warnings."
)
