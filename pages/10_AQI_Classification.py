
"""AEROPULSE AI — Phase 4C CPCB AQI classification."""

import plotly.express as px
import streamlit as st

from modules.openaq_preparation import prepare_phase4a
from modules.aqi_classification import build_cpcb_aqi


st.set_page_config(
    page_title="CPCB AQI Classification | AEROPULSE AI",
    page_icon="🌡️",
    layout="wide",
)

st.title("🌡️ Indian CPCB Air Quality Index")
st.caption(
    "Phase 4C — Pollutant sub-indices and station-level AQI "
    "from real OpenAQ observations."
)

st.info(
    "This page uses real OpenAQ measurements only. Virtual IoT readings, "
    "historical CSV uploads, and AI predictions are excluded. "
    "Raw database observations are never modified."
)

st.warning(
    "AQI is calculated only when the CPCB minimum data requirements "
    "and measurement-unit requirements are met. Missing or incompatible "
    "pollutant data is never replaced with invented values."
)

if st.button("Refresh AQI Analysis", type="primary"):
    st.cache_data.clear()
    st.rerun()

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

c1, c2, c3 = st.columns(3)

c1.metric(
    "Prepared OpenAQ observations",
    f"{len(prepared):,}",
)

c2.metric(
    "Pollutant sub-index rows",
    f"{len(subindices):,}",
)

eligible_count = (
    int(overall["overall_aqi_eligible"].sum())
    if not overall.empty else 0
)

c3.metric(
    "Station-days with valid overall AQI",
    f"{eligible_count:,}",
)

st.divider()


# --------------------------------------------------
# 2. POLLUTANT SUB-INDICES
# --------------------------------------------------

st.subheader("2. Pollutant Sub-Indices")

if subindices.empty:
    st.warning(
        "No pollutant sub-indices could be calculated. "
        "Check whether the OpenAQ measurements use CPCB-compatible units."
    )

else:
    st.caption(
        "Sub-indices are calculated from the required averaging periods: "
        "24-hour averages for PM2.5 and PM10, and 8-hour averages for "
        "CO and O3. The 24-hour calculations require at least 18 valid "
        "hourly values; 8-hour calculations require at least 6."
    )

    st.dataframe(
        subindices.sort_values(
            ["date", "station", "pollutant"],
            ascending=[False, True, True],
        ),
        use_container_width=True,
        hide_index=True,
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
        title="CPCB Pollutant Sub-Indices",
        labels={
            "pollutant": "Pollutant",
            "sub_index": "CPCB sub-index",
            "category": "AQI category",
        },
    )

    st.plotly_chart(fig, use_container_width=True)

st.divider()


# --------------------------------------------------
# 3. OVERALL STATION AQI
# --------------------------------------------------

st.subheader("3. Overall Station AQI")

if overall.empty:
    st.info("No station-level daily AQI results could be generated.")

else:
    valid_overall = overall[
        overall["overall_aqi_eligible"]
    ].copy()

    if valid_overall.empty:
        st.warning(
            "Overall CPCB AQI is currently unavailable. "
            "The CPCB method requires at least three valid pollutant "
            "measurements at a station, including PM2.5 or PM10. "
            "Your current OpenAQ dataset may provide only two "
            "CPCB-compatible pollutant measurements."
        )

    st.dataframe(
        overall.sort_values(
            ["date", "station"],
            ascending=[False, True],
        ),
        use_container_width=True,
        hide_index=True,
    )

    if not valid_overall.empty:

        latest = (
            valid_overall.sort_values("date")
            .groupby("station")
            .tail(1)
        )

        st.subheader("Latest Eligible Station AQI")

        for _, row in latest.iterrows():

            # Use station name directly.
            # This avoids displaying missing city values as "nan".
            station_label = str(row["station"])

            st.metric(
                label=station_label,
                value=int(row["overall_aqi"]),
                delta=row["category"],
            )

            st.caption(
                f"Dominant pollutant: {row['dominant_pollutant']}. "
                f"{row['health_impact']}"
            )

        chart = px.line(
            valid_overall.sort_values("date"),
            x="date",
            y="overall_aqi",
            color="station",
            markers=True,
            title="Daily CPCB AQI by Monitoring Station",
            labels={
                "date": "Date",
                "overall_aqi": "CPCB AQI",
            },
        )

        st.plotly_chart(chart, use_container_width=True)

st.divider()


# --------------------------------------------------
# 4. UNSUPPORTED OR EXCLUDED MEASUREMENTS
# --------------------------------------------------

st.subheader("4. Unsupported or Excluded Measurements")

if excluded.empty:
    st.success(
        "No unsupported pollutant or unit combinations were found."
    )

else:
    st.caption(
        "These readings are not used in CPCB sub-index calculations. "
        "No automatic ppb-to-µg/m³ or other unit conversion is attempted."
    )

    st.dataframe(
        excluded,
        use_container_width=True,
        hide_index=True,
    )

st.divider()


# --------------------------------------------------
# 5. CPCB CATEGORY REFERENCE
# --------------------------------------------------

st.subheader("5. CPCB Category Reference")

reference = [
    {
        "Category": "Good",
        "AQI range": "0–50",
        "Health impact": "Minimal impact",
    },
    {
        "Category": "Satisfactory",
        "AQI range": "51–100",
        "Health impact": "Minor discomfort to sensitive people",
    },
    {
        "Category": "Moderate",
        "AQI range": "101–200",
        "Health impact": "Discomfort for sensitive groups",
    },
    {
        "Category": "Poor",
        "AQI range": "201–300",
        "Health impact": "Breathing discomfort on prolonged exposure",
    },
    {
        "Category": "Very Poor",
        "AQI range": "301–400",
        "Health impact": "Increased risk of respiratory illness",
    },
    {
        "Category": "Severe",
        "AQI range": "401–500",
        "Health impact": "Serious respiratory health impacts",
    },
]

st.dataframe(
    reference,
    use_container_width=True,
    hide_index=True,
)

st.divider()


# --------------------------------------------------
# 6. DOWNLOAD REPORTS
# --------------------------------------------------

if not subindices.empty:
    st.download_button(
        "Download Pollutant Sub-Indices",
        subindices.to_csv(index=False).encode("utf-8"),
        file_name="aeropulse_cpcb_pollutant_subindices.csv",
        mime="text/csv",
    )

if not overall.empty:
    st.download_button(
        "Download Station AQI Report",
        overall.to_csv(index=False).encode("utf-8"),
        file_name="aeropulse_cpcb_station_aqi.csv",
        mime="text/csv",
    )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.caption(
    "Reference: Central Pollution Control Board, About National "
    "Air Quality Index. AQI results are based on the measurements "
    "and averaging periods available in the source dataset."
)
