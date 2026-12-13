
"""AEROPULSE AI — Phase 4C CPCB AQI classification."""

import plotly.express as px
import streamlit as st

from modules.openaq_preparation import prepare_phase4a
from modules.aqi_classification import build_cpcb_aqi
from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe


st.set_page_config(
    page_title="CPCB AQI Classification | AEROPULSE AI",
    page_icon="🌡️",
    layout="wide",
)


# --------------------------------------------------
# PAGE HEADER
# --------------------------------------------------

st.title("🌡️ Indian CPCB Air Quality Index")

st.caption(
    "Understand India's air quality through CPCB pollutant "
    "sub-indices and station-level AQI calculations."
)

st.info(
    "This page uses real OpenAQ measurements only. Virtual IoT readings, "
    "historical CSV uploads, and AI predictions are excluded. "
    "Raw database observations are never modified."
)

st.warning(
    "AQI is calculated only when CPCB minimum data and measurement-unit "
    "requirements are satisfied. Missing or incompatible pollutant data "
    "is never replaced with invented values."
)


if st.button("🔄 Refresh AQI Analysis", type="primary"):
    st.cache_data.clear()
    st.rerun()


# --------------------------------------------------
# LOAD AND PROCESS DATA
# --------------------------------------------------

try:
    with st.spinner("Preparing real OpenAQ observations..."):
        prepared = prepare_phase4a()["prepared"]

    subindices, overall, excluded = build_cpcb_aqi(prepared)

except Exception as error:
    st.error(f"AQI classification failed: {error}")
    st.stop()


if prepared.empty:
    st.warning("No usable real OpenAQ observations are available.")
    st.stop()


# --------------------------------------------------
# 1. AQI DATA AVAILABILITY
# --------------------------------------------------

st.subheader("1. AQI Data Availability")

st.caption(
    "A summary of the real measurements available for CPCB AQI analysis."
)

eligible_count = (
    int(overall["overall_aqi_eligible"].sum())
    if not overall.empty
    else 0
)

c1, c2, c3 = st.columns(3)

c1.metric(
    "Prepared OpenAQ observations",
    f"{len(prepared):,}",
    help="Number of real observations prepared for AQI calculations.",
)

c2.metric(
    "Pollutant sub-index records",
    f"{len(subindices):,}",
    help="Number of pollutant-level CPCB sub-index calculations.",
)

c3.metric(
    "Valid station-days",
    f"{eligible_count:,}",
    help="Station-days meeting the CPCB requirements for overall AQI.",
)

st.divider()


# --------------------------------------------------
# 2. POLLUTANT SUB-INDICES
# --------------------------------------------------

st.subheader("2. Pollutant Sub-Indices")

st.caption(
    "A pollutant sub-index represents the air-quality impact of an "
    "individual pollutant. Higher values indicate greater pollution."
)

if subindices.empty:

    st.warning(
        "No pollutant sub-indices could be calculated. "
        "Check whether OpenAQ measurements use CPCB-compatible units "
        "and averaging periods."
    )

else:

    st.markdown("#### Pollutant Sub-Index Records")

    st.caption(
        "Each row represents a calculated pollutant sub-index for a "
        "monitoring station and date."
    )

    display_dataframe(
        subindices.sort_values(
            ["date", "station", "pollutant"],
            ascending=[False, True, True],
        ),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("#### Pollutant Sub-Index Comparison")

    st.caption(
        "This chart compares CPCB sub-index values across pollutants. "
        "The colour identifies the corresponding AQI category. "
        "Hover over a bar to inspect its station, date, concentration "
        "and averaging period."
    )

    fig = px.bar(
        subindices,
        x="pollutant",
        y="sub_index",
        color="category",
        hover_data=[
            "station",
            "date",
            "concentration",
            "unit",
            "averaging_hours",
        ],
        labels={
            "pollutant": "Pollutant",
            "sub_index": "CPCB Sub-Index",
            "category": "AQI Category",
            "station": "Monitoring Station",
            "date": "Measurement Date",
            "concentration": "Measured Concentration",
            "unit": "Measurement Unit",
            "averaging_hours": "Averaging Period (hours)",
        },
    )

    render_plotly_chart(
        fig,
        title="CPCB Pollutant Sub-Index Comparison",
        height=480,
    )

st.divider()


# --------------------------------------------------
# 3. OVERALL STATION AQI
# --------------------------------------------------

st.subheader("3. Overall Station AQI")

st.caption(
    "Overall AQI represents the combined air-quality condition "
    "at a monitoring station for a particular day."
)

if overall.empty:

    st.info(
        "No station-level daily AQI results could be generated."
    )

else:

    valid_overall = overall[
        overall["overall_aqi_eligible"]
    ].copy()

    if valid_overall.empty:

        st.warning(
            "Overall CPCB AQI is currently unavailable. "
            "The CPCB method requires at least three valid pollutant "
            "measurements at a station, including PM2.5 or PM10. "
            "Your current OpenAQ dataset may provide fewer than the "
            "required compatible measurements."
        )

    st.markdown("#### Station AQI Records")

    st.caption(
        "The table includes eligible and ineligible station-days. "
        "Check the eligibility information before interpreting AQI values."
    )

    display_dataframe(
        overall.sort_values(
            ["date", "station"],
            ascending=[False, True],
        ),
        use_container_width=True,
        hide_index=True,
    )

    if not valid_overall.empty:

        st.markdown("#### Latest Eligible Station AQI")

        st.caption(
            "The latest available eligible AQI result for each "
            "monitoring station."
        )

        latest = (
            valid_overall.sort_values("date")
            .groupby("station")
            .tail(1)
        )

        for _, row in latest.iterrows():

            station_label = str(row["station"])

            with st.container(border=True):

                st.metric(
                    label=station_label,
                    value=int(row["overall_aqi"]),
                    delta=str(row["category"]),
                    help="Latest eligible CPCB AQI calculated for this station.",
                )

                st.caption(
                    f"Dominant pollutant: {row['dominant_pollutant']}. "
                    f"{row['health_impact']}"
                )

        st.markdown("#### Historical Station AQI Trend")

        st.caption(
            "This line chart shows how eligible daily AQI values change "
            "over time. Each line represents a monitoring station. "
            "Higher values indicate poorer air quality."
        )

        chart = px.line(
            valid_overall.sort_values("date"),
            x="date",
            y="overall_aqi",
            color="station",
            markers=True,
            labels={
                "date": "Date",
                "overall_aqi": "CPCB AQI",
                "station": "Monitoring Station",
                "category": "AQI Category",
            },
            hover_data={
                "date": True,
                "overall_aqi": True,
                "station": True,
            },
        )

        render_plotly_chart(
            chart,
            title="Daily CPCB AQI by Monitoring Station",
            height=500,
        )

st.divider()


# --------------------------------------------------
# 4. UNSUPPORTED OR EXCLUDED MEASUREMENTS
# --------------------------------------------------

st.subheader("4. Unsupported or Excluded Measurements")

st.caption(
    "Measurements that could not be used in CPCB sub-index calculations."
)

if excluded.empty:

    st.success(
        "No unsupported pollutant or unit combinations were found."
    )

else:

    st.info(
        "These readings are excluded from CPCB calculations. "
        "No automatic ppb-to-µg/m³ or other unit conversion is attempted."
    )

    display_dataframe(
        excluded,
        use_container_width=True,
        hide_index=True,
    )

st.divider()


# --------------------------------------------------
# 5. CPCB CATEGORY REFERENCE
# --------------------------------------------------

st.subheader("5. CPCB Category Reference")

st.caption(
    "Use this reference to understand the meaning of the calculated "
    "CPCB AQI values."
)

reference = [
    {
        "Category": "Good",
        "AQI Range": "0–50",
        "Health Impact": "Minimal impact",
    },
    {
        "Category": "Satisfactory",
        "AQI Range": "51–100",
        "Health Impact": "Minor discomfort to sensitive people",
    },
    {
        "Category": "Moderate",
        "AQI Range": "101–200",
        "Health Impact": "Discomfort for sensitive groups",
    },
    {
        "Category": "Poor",
        "AQI Range": "201–300",
        "Health Impact": "Breathing discomfort on prolonged exposure",
    },
    {
        "Category": "Very Poor",
        "AQI Range": "301–400",
        "Health Impact": "Increased risk of respiratory illness",
    },
    {
        "Category": "Severe",
        "AQI Range": "401–500",
        "Health Impact": "Serious respiratory health impacts",
    },
]

display_dataframe(
    reference,
    use_container_width=True,
    hide_index=True,
)

st.divider()


# --------------------------------------------------
# 6. DOWNLOAD REPORTS
# --------------------------------------------------

st.subheader("6. Download AQI Reports")

st.caption(
    "Export the calculated pollutant sub-indices and station-level "
    "AQI records for further analysis."
)

download_col1, download_col2 = st.columns(2)

if not subindices.empty:

    download_col1.download_button(
        label="⬇️ Download Pollutant Sub-Indices",
        data=subindices.to_csv(index=False).encode("utf-8"),
        file_name="aeropulse_cpcb_pollutant_subindices.csv",
        mime="text/csv",
        use_container_width=True,
    )

if not overall.empty:

    download_col2.download_button(
        label="⬇️ Download Station AQI Report",
        data=overall.to_csv(index=False).encode("utf-8"),
        file_name="aeropulse_cpcb_station_aqi.csv",
        mime="text/csv",
        use_container_width=True,
    )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "Reference: Central Pollution Control Board — National Air Quality "
    "Index. Results depend on the measurements, compatible units "
    "and averaging periods available in the source dataset."
)
