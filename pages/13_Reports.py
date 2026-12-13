"""
AEROPULSE AI
Phase 6A - Reports and Downloads
"""

import streamlit as st
from modules.table_style import display_dataframe
import pandas as pd

from modules.openaq_storage import load_observations
from modules.report_generator import report_csv


# ==========================================================
# PAGE HEADER
# ==========================================================

st.title("📑 Reports & Downloads")

st.caption(
    "Export real-world air-quality monitoring observations."
)

st.divider()


# ==========================================================
# LOAD DATA
# ==========================================================

@st.cache_data(ttl=60)
def load_report_data():

    data = load_observations()

    if data is None or data.empty:
        return pd.DataFrame()

    data = data.copy()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        errors="coerce",
        utc=True,
    )

    data = data.dropna(
        subset=["timestamp"]
    )

    return data


try:

    with st.spinner("Preparing report data..."):

        df = load_report_data()

except Exception as error:

    st.error(
        f"Unable to prepare report: {error}"
    )

    st.stop()


# ==========================================================
# EMPTY DATA
# ==========================================================

if df.empty:

    st.warning(
        "No monitoring observations are available "
        "for report generation."
    )

    st.stop()


# ==========================================================
# REPORT SUMMARY
# ==========================================================

st.subheader("Available Report Data")

col1, col2, col3 = st.columns(3)

col1.metric(
    "Total Records",
    f"{len(df):,}",
)

col2.metric(
    "Monitoring Stations",
    f"{df['station'].nunique():,}",
)

col3.metric(
    "Pollutants",
    f"{df['pollutant'].nunique():,}",
)


st.divider()


# ==========================================================
# REPORT FILTERS
# ==========================================================

st.subheader("Generate CSV Report")

pollutants = sorted(
    df["pollutant"].dropna().unique().tolist()
)

selected_pollutants = st.multiselect(
    "Select pollutants",
    pollutants,
    default=pollutants,
)

stations = sorted(
    df["station"].dropna().unique().tolist()
)

selected_stations = st.multiselect(
    "Select monitoring stations",
    stations,
)

min_date = df["timestamp"].min().date()
max_date = df["timestamp"].max().date()

date_range = st.date_input(
    "Select date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)


# ==========================================================
# FILTER DATA
# ==========================================================

filtered = df.copy()

if selected_pollutants:

    filtered = filtered[
        filtered["pollutant"].isin(
            selected_pollutants
        )
    ]

else:

    filtered = filtered.iloc[0:0]


if selected_stations:

    filtered = filtered[
        filtered["station"].isin(
            selected_stations
        )
    ]


if isinstance(date_range, (tuple, list)) and len(date_range) == 2:

    start_date, end_date = date_range

    filtered = filtered[
        (filtered["timestamp"].dt.date >= start_date)
        &
        (filtered["timestamp"].dt.date <= end_date)
    ]


# ==========================================================
# PREVIEW AND DOWNLOAD
# ==========================================================

st.subheader("Report Preview")

st.write(
    f"Records matching your filters: **{len(filtered):,}**"
)

if filtered.empty:

    st.info(
        "No records match the selected filters."
    )

else:

    display_dataframe(
        filtered.head(100),
        use_container_width=True,
        hide_index=True,
    )

    csv_data = report_csv(filtered)

    st.download_button(
        label="⬇️ Download CSV Report",
        data=csv_data,
        file_name="aeropulse_air_quality_report.csv",
        mime="text/csv",
        use_container_width=True,
    )


st.divider()

st.caption(
    "Reports contain stored OpenAQ observations. "
    "They do not represent official AQI health assessments."
)
