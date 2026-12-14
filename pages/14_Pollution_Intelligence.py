"""AEROPULSE AI — Phase 8A Pollution Intelligence."""

import plotly.express as px
import streamlit as st

from modules.openaq_preparation import load_raw_openaq
from modules.pollution_intelligence import analyze_pollution_intelligence
from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe


st.title("Pollution Intelligence")
st.caption(
    "Identify station-level pollution hotspots, compare recent changes, "
    "and understand why a location is being flagged."
)
st.info(
    "This analysis uses real OpenAQ observations only. Historical uploads "
    "and simulated IoT readings are not mixed into this analysis."
)

with st.spinner("Loading real OpenAQ observations..."):
    try:
        raw = load_raw_openaq()
        result = analyze_pollution_intelligence(raw)
    except Exception as exc:
        st.error(f"Pollution intelligence could not be generated: {exc}")
        st.stop()

stations = result["stations"]
if stations.empty:
    st.warning(result["message"])
    st.stop()

st.caption(result["message"])
if result.get("as_of") is not None:
    st.caption(
        "Analysis reference date: "
        + result["as_of"].strftime("%d %b %Y UTC")
        + " | Comparison: latest 7 days vs preceding 7 days"
    )

with st.expander("Analysis settings and interpretation", expanded=False):
    pm25_threshold = st.number_input(
        "PM2.5 screening threshold (µg/m³)",
        min_value=1.0,
        max_value=500.0,
        value=60.0,
        step=5.0,
        help=(
            "A configurable screening threshold for this dashboard, not "
            "an official CPCB AQI category or health determination."
        ),
    )
    st.markdown(
        "- **Relative hotspot:** station is at or above the 75th percentile "
        "among stations with comparable pollutant and unit data.\n"
        "- **Increasing:** latest 7-day mean is at least 10% above the "
        "preceding 7-day mean.\n"
        "- **Decreasing:** latest 7-day mean is at least 10% below the "
        "preceding 7-day mean.\n"
        "- **Insufficient data:** fewer than two distinct daily averages "
        "exist in either comparison window."
    )

# Recalculate using the selected threshold without reloading the database.
result = analyze_pollution_intelligence(raw, pm25_threshold=pm25_threshold)
stations = result["stations"]

available_pollutants = sorted(stations["pollutant"].dropna().unique())
selected_pollutant = st.selectbox(
    "Pollutant", available_pollutants,
    index=available_pollutants.index("pm25") if "pm25" in available_pollutants else 0,
)
view = stations[stations["pollutant"] == selected_pollutant].copy()

valid = view[view["latest_7d_mean"].notna()]
hotspots = view[view["relative_hotspot"]]
increasing = view[view["trend"] == "Increasing"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Stations analysed", f"{view['station'].nunique():,}")
c2.metric("Relative hotspots", f"{hotspots['station'].nunique():,}")
c3.metric("Increasing trends", f"{increasing['station'].nunique():,}")
c4.metric("Comparable stations", f"{valid['station'].nunique():,}")

st.subheader("Station intelligence")
if valid.empty:
    st.warning(
        "There are not enough observations in both 7-day windows for this "
        "pollutant. Try another pollutant or wait for more measurements."
    )
else:
    chart_data = valid.sort_values("latest_7d_mean", ascending=False)
    fig = px.bar(
        chart_data,
        x="station",
        y="latest_7d_mean",
        color="status",
        hover_data=["change_percent", "trend", "peer_percentile", "unit"],
        title=f"{selected_pollutant.upper()} — latest 7-day station mean",
        labels={
            "station": "Monitoring station",
            "latest_7d_mean": "7-day mean",
            "status": "Intelligence status",
        },
    )
    fig.update_layout(xaxis_tickangle=-30)
    render_plotly_chart(fig, use_container_width=True)

    st.subheader("Explainable findings")
    display_columns = [
        "station", "city", "pollutant", "unit",
        "latest_7d_mean", "previous_7d_mean", "change_percent",
        "trend", "peer_percentile", "status", "explanation",
        "latest_observation_date", "data_age_days",
    ]
    display_columns = [c for c in display_columns if c in view.columns]
    display_dataframe(
        view[display_columns],
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        "Download pollution intelligence CSV",
        data=view.to_csv(index=False).encode("utf-8"),
        file_name=f"aeropulse_{selected_pollutant}_pollution_intelligence.csv",
        mime="text/csv",
    )

st.subheader("How to interpret this result")
st.warning(
    "A statistical hotspot is a comparison signal, not proof of a pollution "
    "source, regulatory violation, sensor fault, or health emergency. "
    "Check measurement units, station coverage, freshness, and nearby "
    "stations before drawing conclusions."
)
st.caption("AEROPULSE AI | Phase 8A | Pollution Intelligence")
