"""AEROPULSE AI — Phase 8A Pollution Intelligence."""

import plotly.express as px
import streamlit as st
import pandas as pd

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

# ============================================================
# PHASE 10B — ADVANCED POLLUTION PATTERN ANALYSIS
# ============================================================

st.divider()

st.header("Advanced Pollution Pattern Analysis")

st.caption(
    "Explore recurring hourly peaks, weekday/weekend differences, "
    "daily trends, and station-level variability using real "
    "OpenAQ observations."
)

st.info(
    "This section analyses real OpenAQ observations only. "
    "Timestamps are interpreted in UTC. Missing periods are not "
    "interpolated, and historical uploads or simulated IoT "
    "readings are not mixed into this analysis."
)

from modules.pollution_patterns import analyze_pollution_patterns


if raw.empty:
    st.info(
        "Pattern analysis requires real OpenAQ observations."
    )

else:
    pattern_pollutants = sorted(
        raw["pollutant"]
        .dropna()
        .astype(str)
        .str.strip()
        .str.lower()
        .unique()
    )

    if not pattern_pollutants:
        st.warning(
            "No pollutant labels are available in the OpenAQ observations."
        )

    else:
        pattern_default = (
            pattern_pollutants.index(selected_pollutant)
            if selected_pollutant in pattern_pollutants
            else 0
        )

        pattern_controls = st.columns(3)

        pattern_pollutant = pattern_controls[0].selectbox(
            "Pattern pollutant",
            pattern_pollutants,
            index=pattern_default,
            key="pattern_analysis_pollutant",
        )

        pattern_window = pattern_controls[1].selectbox(
            "Pattern analysis window",
            [7, 14, 30, 90],
            index=2,
            format_func=lambda value: f"Last {value} days",
            key="pattern_analysis_window",
        )

        pattern_minimum = pattern_controls[2].number_input(
            "Minimum observations per station",
            min_value=1,
            max_value=10000,
            value=24,
            step=1,
            key="pattern_analysis_minimum",
        )

        try:
            pattern_result = analyze_pollution_patterns(
                raw,
                pollutant=pattern_pollutant,
                window_days=int(pattern_window),
                minimum_observations=int(pattern_minimum),
            )

            pattern_stations = pattern_result["stations"]

            if pattern_stations.empty:
                st.warning(pattern_result["message"])

            else:
                st.caption(
                    f"Reference observation: "
                    f"{pattern_result['as_of']:%Y-%m-%d %H:%M UTC} | "
                    f"Window: {pattern_window} days | "
                    "Hourly and weekday profiles use UTC."
                )

                pc1, pc2, pc3, pc4 = st.columns(4)

                pc1.metric(
                    "Stations analysed",
                    f"{len(pattern_stations):,}",
                )

                pc2.metric(
                    "Observations analysed",
                    f"{int(pattern_stations['observations'].sum()):,}",
                )

                pc3.metric(
                    "Stations with recurring peak",
                    f"{int(pattern_stations['recurring_peak_hour_utc'].notna().sum()):,}",
                )

                pc4.metric(
                    "Increasing daily trend",
                    f"{int(pattern_stations['trend'].eq('Gradually increasing').sum()):,}",
                )

                pattern_station_names = (
                    pattern_stations["station"]
                    .astype(str)
                    .tolist()
                )

                chosen_station = st.selectbox(
                    "Station for detailed pattern profiles",
                    pattern_station_names,
                    key="pattern_analysis_station",
                )

                chosen_hourly = pattern_result[
                    "hourly_profile"
                ].query(
                    "station == @chosen_station "
                    "and pollutant == @pattern_pollutant"
                ).sort_values("hour")

                chosen_weekday = pattern_result[
                    "weekday_profile"
                ].query(
                    "station == @chosen_station "
                    "and pollutant == @pattern_pollutant"
                ).sort_values("weekday")

                chosen_daily = pattern_result[
                    "daily_profile"
                ].query(
                    "station == @chosen_station "
                    "and pollutant == @pattern_pollutant"
                ).sort_values("date")

                chart_left, chart_right = st.columns(2)

                with chart_left:
                    if not chosen_hourly.empty:
                        hourly_figure = px.line(
                            chosen_hourly,
                            x="hour",
                            y="mean_value",
                            markers=True,
                            title=(
                                "Average concentration by hour — "
                                f"{chosen_station}"
                            ),
                            labels={
                                "hour": "Hour of day (UTC)",
                                "mean_value": (
                                    f"Mean ({chosen_hourly['unit'].iloc[0]})"
                                ),
                            },
                        )

                        hourly_figure.update_xaxes(dtick=2)

                        render_plotly_chart(
                            hourly_figure,
                            use_container_width=True,
                        )

                with chart_right:
                    if not chosen_weekday.empty:
                        weekday_figure = px.bar(
                            chosen_weekday,
                            x="weekday_name",
                            y="mean_value",
                            title=(
                                "Average concentration by weekday — "
                                f"{chosen_station}"
                            ),
                            labels={
                                "weekday_name": "Day",
                                "mean_value": (
                                    f"Mean ({chosen_weekday['unit'].iloc[0]})"
                                ),
                            },
                        )

                        render_plotly_chart(
                            weekday_figure,
                            use_container_width=True,
                        )

                if not chosen_daily.empty:
                    daily_figure = px.line(
                        chosen_daily,
                        x="date",
                        y="daily_mean",
                        markers=True,
                        title=(
                            f"Daily mean trend — {chosen_station}"
                        ),
                        labels={
                            "date": "Date (UTC)",
                            "daily_mean": (
                                f"Daily mean ({chosen_daily['unit'].iloc[0]})"
                            ),
                        },
                    )

                    render_plotly_chart(
                        daily_figure,
                        use_container_width=True,
                    )

                pattern_columns = [
                    "station",
                    "unit",
                    "observations",
                    "active_days",
                    "mean_value",
                    "variability_cv_percent",
                    "overall_peak_hour_utc",
                    "recurring_peak_hour_utc",
                    "recurring_peak_share_percent",
                    "weekday_mean",
                    "weekend_mean",
                    "weekend_difference_percent",
                    "daily_trend_percent_per_day",
                    "trend",
                    "pattern_summary",
                ]

                display_dataframe(
                    pattern_stations[pattern_columns],
                    use_container_width=True,
                    hide_index=True,
                )

                st.download_button(
                    "Download pollution pattern analysis CSV",
                    data=pattern_stations.to_csv(
                        index=False
                    ).encode("utf-8"),
                    file_name=(
                        f"aeropulse_{pattern_pollutant}_"
                        "pollution_patterns.csv"
                    ),
                    mime="text/csv",
                    key="download_pollution_patterns",
                )

        except Exception as pattern_error:
            st.error(
                "Pollution pattern analysis could not be generated: "
                f"{pattern_error}"
            )


with st.expander(
    "Pattern analysis methodology and limitations"
):
    st.markdown(
        "- The analysis window is anchored to the latest valid "
        "OpenAQ observation.\n"
        "- Hourly and weekday profiles are descriptive averages, "
        "not causal explanations.\n"
        "- Recurring peak hour is reported only when a daily peak "
        "hour repeats on at least 30% of days with at least three "
        "observed hours.\n"
        "- Daily trend is a simple linear slope normalized by the "
        "window mean; it is not a forecast.\n"
        "- UTC is used because station-local timezone metadata is "
        "not guaranteed.\n"
        "- Missing observations are not filled or interpolated; "
        "uneven sampling can affect profiles.\n"
        "- A pattern does not identify an emission source or "
        "establish a health or regulatory conclusion."
    )

# ============================================================
# PHASE 10D — ENVIRONMENTAL IMPACT ASSESSMENT
# ============================================================

st.divider()
st.header("Environmental Impact Assessment")

st.caption(
    "Assess observed pollution levels, recorded threshold exceedances, "
    "station comparisons, and data coverage using real OpenAQ measurements."
)

st.info(
    "This is a descriptive environmental screening tool. Thresholds are "
    "user-configured reference values, not automatically verified regulatory "
    "limits. Exceedance percentages describe recorded observations only; "
    "they do not estimate continuous exposure, personal exposure, or health risk."
)

from modules.environmental_impact import assess_environmental_impact


if raw.empty:
    st.info(
        "Environmental impact assessment requires real OpenAQ observations."
    )

else:
    impact_source = raw.copy()

    impact_pollutants = sorted(
        impact_source["pollutant"]
        .dropna()
        .astype(str)
        .str.strip()
        .str.lower()
        .unique()
    )

    if not impact_pollutants:
        st.warning("No pollutant labels are available for assessment.")

    else:
        impact_default = (
            impact_pollutants.index(selected_pollutant)
            if selected_pollutant in impact_pollutants
            else 0
        )

        impact_pollutant = st.selectbox(
            "Assessment pollutant",
            impact_pollutants,
            index=impact_default,
            key="phase10d_pollutant",
        )

        impact_pollutant_rows = impact_source[
            impact_source["pollutant"]
            .astype(str)
            .str.strip()
            .str.lower()
            .eq(impact_pollutant)
        ].copy()

        impact_units = sorted(
            impact_pollutant_rows["unit"]
            .dropna()
            .astype(str)
            .str.strip()
            .unique()
        )

        if not impact_units:
            st.warning(
                "No measurement units are reported for this pollutant."
            )

        else:
            impact_unit = st.selectbox(
                "Measurement unit",
                impact_units,
                key="phase10d_unit",
            )

            impact_unit_values = pd.to_numeric(
                impact_pollutant_rows.loc[
                    impact_pollutant_rows["unit"]
                    .astype(str)
                    .str.strip()
                    .eq(impact_unit),
                    "value",
                ],
                errors="coerce",
            )

            impact_unit_values = impact_unit_values[
                impact_unit_values.notna()
                & (impact_unit_values >= 0)
            ]

            if impact_unit_values.empty:
                st.warning(
                    "No valid numeric measurements are available for this "
                    "pollutant and unit."
                )

            else:
                # The default is a data-derived reference, not a health limit.
                default_threshold = float(
                    impact_unit_values.quantile(0.75)
                )

                if default_threshold <= 0:
                    default_threshold = max(
                        float(impact_unit_values.max()), 1.0
                    )

                threshold_max = max(
                    float(impact_unit_values.max()) * 10,
                    default_threshold * 2,
                    1.0,
                )

                impact_controls = st.columns(3)

                with impact_controls[0]:
                    impact_window = st.selectbox(
                        "Assessment window",
                        [7, 14, 30, 60, 90],
                        index=2,
                        format_func=lambda value: f"Last {value} days",
                        key="phase10d_window",
                    )

                with impact_controls[1]:
                    impact_threshold = st.number_input(
                        f"Screening threshold ({impact_unit})",
                        min_value=0.000001,
                        max_value=threshold_max,
                        value=min(default_threshold, threshold_max),
                        key="phase10d_threshold",
                        help=(
                            "The initial value is the 75th percentile of "
                            "available measurements for this pollutant and "
                            "unit. Change it to your chosen screening "
                            "reference. It is not an official standard."
                        ),
                    )

                with impact_controls[2]:
                    impact_minimum = st.number_input(
                        "Minimum observations per station",
                        min_value=1,
                        max_value=10000,
                        value=3,
                        step=1,
                        key="phase10d_minimum",
                    )

                try:
                    impact_result = assess_environmental_impact(
                        impact_source,
                        pollutant=impact_pollutant,
                        unit=impact_unit,
                        threshold=float(impact_threshold),
                        window_days=int(impact_window),
                        minimum_observations=int(impact_minimum),
                    )

                    impact_stations = impact_result["stations"]
                    impact_summary = impact_result["summary"]

                    if impact_stations.empty:
                        st.warning(impact_result["message"])

                    else:
                        st.caption(
                            f"{impact_result['message']} "
                            f"Reference observation: "
                            f"{impact_result['as_of']:%Y-%m-%d %H:%M UTC}. "
                            f"Window: {impact_window} days."
                        )

                        ic1, ic2, ic3, ic4 = st.columns(4)

                        ic1.metric(
                            "Stations assessed",
                            f"{impact_summary['stations_assessed']:,}",
                        )

                        ic2.metric(
                            "Valid observations",
                            f"{impact_summary['observations']:,}",
                        )

                        ic3.metric(
                            "Mean concentration",
                            f"{impact_summary['mean_concentration']:.2f} "
                            f"{impact_unit}",
                        )

                        ic4.metric(
                            "Recorded exceedances",
                            f"{impact_summary['exceedance_percent']:.1f}%",
                        )

                        st.subheader("Recorded exceedance assessment")

                        st.write(
                            f"**Selected screening threshold:** "
                            f"{impact_threshold:g} {impact_unit}"
                        )

                        st.write(
                            f"**Observations above threshold:** "
                            f"{impact_summary['exceedance_observations']:,} "
                            f"of {impact_summary['observations']:,}"
                        )

                        st.write(
                            f"**Stations with at least one recorded "
                            f"exceedance:** "
                            f"{impact_summary['stations_with_exceedances']:,}"
                        )

                        chart_data = impact_stations.sort_values(
                            "exceedance_percent",
                            ascending=False,
                        )

                        impact_figure = px.bar(
                            chart_data,
                            x="station",
                            y="exceedance_percent",
                            color="screening_status",
                            hover_data=[
                                "observations",
                                "exceedance_observations",
                                "exceedance_days",
                                "mean_concentration",
                                "maximum_concentration",
                                "observation_coverage_percent",
                            ],
                            title=(
                                f"{impact_pollutant.upper()} recorded "
                                "exceedance percentage by station"
                            ),
                            labels={
                                "station": "Monitoring station",
                                "exceedance_percent": (
                                    "Recorded observations above threshold (%)"
                                ),
                                "screening_status": "Screening status",
                            },
                        )

                        impact_figure.update_layout(
                            xaxis_tickangle=-30,
                            yaxis_range=[0, 100],
                        )

                        render_plotly_chart(
                            impact_figure,
                            use_container_width=True,
                        )

                        st.subheader("Station-level environmental indicators")

                        impact_columns = [
                            "station",
                            "city",
                            "pollutant",
                            "unit",
                            "observations",
                            "observed_days",
                            "observation_coverage_percent",
                            "mean_concentration",
                            "median_concentration",
                            "maximum_concentration",
                            "p95_concentration",
                            "exceedance_observations",
                            "exceedance_days",
                            "exceedance_percent",
                            "screening_status",
                            "latest_observation",
                            "data_age_days",
                            "assessment_note",
                        ]

                        impact_columns = [
                            column
                            for column in impact_columns
                            if column in impact_stations.columns
                        ]

                        display_dataframe(
                            impact_stations[impact_columns],
                            use_container_width=True,
                            hide_index=True,
                        )

                        st.download_button(
                            "Download environmental assessment CSV",
                            data=impact_stations.to_csv(
                                index=False
                            ).encode("utf-8"),
                            file_name=(
                                f"aeropulse_{impact_pollutant}_"
                                "environmental_impact_assessment.csv"
                            ),
                            mime="text/csv",
                            key="phase10d_download",
                        )

                except Exception as impact_error:
                    st.error(
                        "Environmental impact assessment failed: "
                        f"{impact_error}"
                    )


with st.expander(
    "Environmental impact assessment methodology and limitations"
):
    st.markdown(
        "- The analysis uses real OpenAQ observations only.\n"
        "- Pollutants and measurement units are analysed separately; "
        "values from different units are never combined.\n"
        "- The analysis window is anchored to the latest valid observation "
        "for the selected pollutant and unit.\n"
        "- The initial threshold is the 75th percentile of available "
        "measurements. It is a data-derived screening reference, not an "
        "official regulatory or health threshold.\n"
        "- Exceedance percentage is the proportion of recorded observations "
        "strictly above the selected threshold.\n"
        "- Exceedance days count calendar days with at least one recorded "
        "value above the threshold. They do not represent continuous "
        "exposure duration.\n"
        "- Observation coverage is the percentage of days with at least "
        "one valid observation in the selected window. It is not a guarantee "
        "of complete or uniform sampling.\n"
        "- A station with sparse observations may not be comparable to a "
        "station with frequent observations.\n"
        "- This analysis does not identify emission sources, establish "
        "regulatory violations, estimate personal exposure, or diagnose "
        "health effects.\n"
        "- Missing observations are not filled or interpolated."
    )
