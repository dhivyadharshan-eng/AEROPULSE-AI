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

# Phase 10A — coordinate-aware spatial intelligence.
st.divider()
st.header("Spatial Intelligence")
st.caption(
    "Compare each monitoring station with nearby stations using the same "
    "pollutant and measurement unit. This is a relative spatial comparison, "
    "not an official AQI or regulatory assessment."
)

from modules.spatial_intelligence import analyze_spatial_intelligence

spatial_source = raw.copy()
if spatial_source.empty:
    st.info("Spatial intelligence requires real OpenAQ observations.")
else:
    spatial_pollutants = sorted(
        spatial_source["pollutant"].dropna().astype(str).str.lower().unique()
    )
    spatial_default = spatial_pollutants.index(selected_pollutant) if selected_pollutant in spatial_pollutants else 0
    spatial_pollutant = st.selectbox(
        "Spatial pollutant", spatial_pollutants, index=spatial_default,
        key="spatial_intelligence_pollutant",
    )
    spatial_units = sorted(
        spatial_source.loc[
            spatial_source["pollutant"].astype(str).str.lower() == spatial_pollutant,
            "unit",
        ].fillna("unit not reported").astype(str).unique()
    ) if "unit" in spatial_source else ["unit not reported"]
    spatial_unit = st.selectbox("Spatial measurement unit", spatial_units, key="spatial_intelligence_unit")
    spatial_controls = st.columns(2)
    spatial_radius = spatial_controls[0].slider(
        "Nearby comparison radius (km)", min_value=1, max_value=100,
        value=25, step=1, key="spatial_intelligence_radius",
    )
    spatial_window = spatial_controls[1].selectbox(
        "Analysis window", [7, 14, 30], index=0,
        format_func=lambda value: f"Last {value} days",
        key="spatial_intelligence_window",
    )
    try:
        spatial_result = analyze_spatial_intelligence(
            spatial_source,
            pollutant=spatial_pollutant,
            unit=spatial_unit,
            radius_km=float(spatial_radius),
            window_days=int(spatial_window),
        )
        spatial_stations = spatial_result["stations"]
        if spatial_stations.empty:
            st.warning(spatial_result["message"])
        else:
            st.caption(
                f"Reference observation: {spatial_result['as_of']:%Y-%m-%d %H:%M UTC} | "
                f"Stations without valid coordinates excluded from this analysis: "
                f"{spatial_result['excluded_without_coordinates']:,}"
            )
            sc1, sc2, sc3, sc4 = st.columns(4)
            sc1.metric("Mapped stations", f"{len(spatial_stations):,}")
            sc2.metric("Stations with nearby peers", f"{int((spatial_stations['nearby_station_count'] > 0).sum()):,}")
            sc3.metric("Higher than nearby peers", f"{int((spatial_stations['spatial_status'] == 'Higher than nearby peers').sum()):,}")
            sc4.metric("Analysis radius", f"{spatial_radius} km")

            import plotly.express as px
            mapped = spatial_stations.dropna(subset=["latitude", "longitude"]).copy()
            if not mapped.empty:
                map_figure = px.scatter_mapbox(
                    mapped,
                    lat="latitude", lon="longitude", color="mean_value",
                    size="observations", hover_name="station",
                    hover_data={
                        "city": True, "mean_value": ":.2f", "unit": True,
                        "nearby_station_count": True,
                        "difference_from_peer_percent": ":.1f",
                        "spatial_status": True, "latitude": False, "longitude": False,
                    },
                    color_continuous_scale="YlOrRd", zoom=3,
                    title=f"{spatial_pollutant.upper()} station means — {spatial_window}-day window",
                )
                map_figure.update_layout(mapbox_style="open-street-map", margin={"r": 0, "t": 40, "l": 0, "b": 0})
                render_plotly_chart(map_figure, use_container_width=True)

            spatial_columns = [
                "station", "city", "mean_value", "unit", "observations",
                "active_days", "nearby_station_count", "nearest_peer_km",
                "nearby_peer_mean", "difference_from_peer_percent",
                "peer_percentile", "spatial_status", "latest_observation",
            ]
            display_dataframe(
                spatial_stations[spatial_columns],
                use_container_width=True, hide_index=True,
            )
            st.download_button(
                "Download spatial intelligence CSV",
                data=spatial_stations.to_csv(index=False).encode("utf-8"),
                file_name=f"aeropulse_{spatial_pollutant}_spatial_intelligence.csv",
                mime="text/csv",
                key="download_spatial_intelligence",
            )
    except Exception as spatial_error:
        st.error(f"Spatial intelligence could not be generated: {spatial_error}")

with st.expander("Spatial analysis methodology and limitations"):
    st.markdown(
        "- Station values are averaged over the selected window, anchored to the latest available observation.\n"
        "- Nearby peers are defined by the selected great-circle distance radius.\n"
        "- Comparisons are made only for the same pollutant and measurement unit.\n"
        "- A station is labelled higher/lower when its mean differs from the nearby-peer mean by at least 20%.\n"
        "- Missing or invalid coordinates exclude a record from spatial analysis only; stored observations are unchanged.\n"
        "- Sparse monitoring coverage, different sensor siting, and non-synchronous observations can affect comparisons.\n"
        "- A spatial difference does not identify an emission source or establish a health or regulatory conclusion."
    )
