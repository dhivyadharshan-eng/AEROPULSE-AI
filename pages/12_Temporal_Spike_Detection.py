"""
AEROPULSE AI — Phase 5B
Temporal Pollution Spike Detection Dashboard.
"""

import streamlit as st
from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe
import pandas as pd
import plotly.express as px

from modules.data_cleaning import clean_openaq_data

from modules.temporal_spike_detection import (
    detect_temporal_spikes,
)


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Temporal Spike Detection | AEROPULSE AI",
    page_icon="📈",
    layout="wide",
)

st.title("📈 Temporal Pollution Spike Detection")

st.caption(
    "Phase 5B — Detect sudden pollution increases "
    "using historical sensor behaviour."
)

st.info(
    "This module analyzes real OpenAQ observations. "
    "It compares each measurement against previous "
    "observations from the same sensor, pollutant and unit."
)


# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

@st.cache_data(ttl=60)
def load_data():

    df, report = clean_openaq_data()

    return df, report


try:

    with st.spinner(
        "Loading validated OpenAQ observations..."
    ):

        df, report = load_data()

except Exception as error:

    st.error(
        f"Unable to load OpenAQ data: {error}"
    )

    st.stop()


if df is None or df.empty:

    st.warning(
        "No validated OpenAQ observations are available."
    )

    st.stop()


# --------------------------------------------------
# DATA OVERVIEW
# --------------------------------------------------

st.subheader("1. Data Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Observations",
    f"{len(df):,}",
)

c2.metric(
    "Monitoring Sensors",
    f"{df['sensor_id'].nunique():,}",
)

c3.metric(
    "Pollutants",
    f"{df['pollutant'].nunique():,}",
)

c4.metric(
    "Monitoring Stations",
    f"{df['station'].nunique():,}",
)


# --------------------------------------------------
# DETECTION CONFIGURATION
# --------------------------------------------------

st.divider()

st.subheader("2. Detection Configuration")

col1, col2, col3, col4 = st.columns(4)

window = col1.number_input(
    "Historical Window",
    min_value=5,
    max_value=100,
    value=24,
    step=1,
)

min_periods = col2.number_input(
    "Minimum Previous Readings",
    min_value=2,
    max_value=int(window),
    value=min(12, int(window)),
    step=1,
)

increase_pct = col3.number_input(
    "Minimum Increase (%)",
    min_value=10.0,
    max_value=500.0,
    value=50.0,
    step=5.0,
)

robust_threshold = col4.number_input(
    "Robust Z-Score Threshold",
    min_value=1.0,
    max_value=10.0,
    value=3.5,
    step=0.5,
)


st.caption(
    "Only previous readings are used to calculate "
    "the historical baseline."
)


# --------------------------------------------------
# RUN DETECTION
# --------------------------------------------------

if st.button(
    "🔍 Run Temporal Spike Detection",
    type="primary",
    use_container_width=True,
):

    try:

        with st.spinner(
            "Analyzing historical pollution patterns..."
        ):

            results = detect_temporal_spikes(
                df,
                window=int(window),
                min_periods=int(min_periods),
                min_increase_pct=float(increase_pct),
                robust_z_threshold=float(robust_threshold),
            )

        st.session_state[
            "phase5b_results"
        ] = results

        st.session_state[
            "phase5b_parameters"
        ] = {
            "window": int(window),
            "min_periods": int(min_periods),
            "increase_pct": float(increase_pct),
            "robust_threshold": float(robust_threshold),
        }

        st.success(
            "Temporal spike detection completed successfully."
        )

    except Exception as error:

        st.error(
            f"Detection failed: {error}"
        )


# --------------------------------------------------
# DISPLAY RESULTS
# --------------------------------------------------

results = st.session_state.get(
    "phase5b_results"
)

if results is None:

    st.warning(
        "Run temporal spike detection to view results."
    )

    st.stop()


if results.empty:

    st.warning(
        "No observations could be analyzed."
    )

    st.stop()


st.divider()

st.subheader("3. Detection Results")


spikes = results[
    results["temporal_spike"]
].copy()


high_count = (
    spikes["spike_severity"] == "High"
).sum()

medium_count = (
    spikes["spike_severity"] == "Medium"
).sum()

low_count = (
    spikes["spike_severity"] == "Low"
).sum()


a, b, c, d = st.columns(4)

a.metric(
    "Total Spikes",
    f"{len(spikes):,}",
)

b.metric(
    "High Severity",
    int(high_count),
)

c.metric(
    "Medium Severity",
    int(medium_count),
)

d.metric(
    "Low Severity",
    int(low_count),
)


st.metric(
    "Analyzed Observations",
    f"{len(results):,}",
)


# --------------------------------------------------
# SEVERITY DISTRIBUTION
# --------------------------------------------------

st.divider()

st.subheader("4. Spike Severity Distribution")


if spikes.empty:

    st.success(
        "No temporal pollution spikes were detected "
        "using the selected thresholds."
    )

else:

    severity_summary = (
        spikes.groupby("spike_severity")
        .size()
        .reindex(
            ["High", "Medium", "Low"],
            fill_value=0,
        )
        .reset_index(name="count")
    )

    fig = px.bar(
        severity_summary,
        x="spike_severity",
        y="count",
        color="spike_severity",
        title="Temporal Pollution Spikes by Severity",
        labels={
            "spike_severity": "Severity",
            "count": "Detected spikes",
        },
    )

    fig.update_layout(
        template="plotly_white",
    )

    render_plotly_chart(
        fig,
        use_container_width=True,
    )


# --------------------------------------------------
# FILTERS
# --------------------------------------------------

st.divider()

st.subheader("5. Filter Detected Spikes")

f1, f2, f3 = st.columns(3)


pollutants = sorted(
    results["pollutant"].dropna().unique()
)

selected_pollutant = f1.selectbox(
    "Pollutant",
    ["All"] + pollutants,
)


selected_severity = f2.multiselect(
    "Severity",
    ["High", "Medium", "Low"],
    default=["High", "Medium", "Low"],
)


stations = sorted(
    spikes["station"].dropna().astype(str).unique()
) if not spikes.empty else []


selected_station = f3.selectbox(
    "Monitoring Station",
    ["All"] + stations,
)


filtered_spikes = spikes.copy()


if selected_pollutant != "All":

    filtered_spikes = filtered_spikes[
        filtered_spikes["pollutant"]
        == selected_pollutant
    ]


filtered_spikes = filtered_spikes[
    filtered_spikes["spike_severity"].isin(
        selected_severity
    )
]


if selected_station != "All":

    filtered_spikes = filtered_spikes[
        filtered_spikes["station"].astype(str)
        == selected_station
    ]


st.metric(
    "Matching Temporal Spikes",
    f"{len(filtered_spikes):,}",
)


# --------------------------------------------------
# SPIKE HISTORY TABLE
# --------------------------------------------------

st.divider()

st.subheader("6. Detected Pollution Spikes")


if filtered_spikes.empty:

    st.info(
        "No spikes match the selected filters."
    )

else:

    display_columns = [
        "station",
        "sensor_id",
        "pollutant",
        "timestamp",
        "value",
        "unit",
        "baseline_median",
        "percentage_increase",
        "temporal_robust_z",
        "spike_severity",
        "spike_reason",
    ]

    display_columns = [
        column
        for column in display_columns
        if column in filtered_spikes.columns
    ]

    display_dataframe(
        filtered_spikes[
            display_columns
        ].sort_values(
            "timestamp",
            ascending=False,
        ),
        use_container_width=True,
        hide_index=True,
    )


# --------------------------------------------------
# SENSOR TIMELINE
# --------------------------------------------------

st.divider()

st.subheader("7. Sensor Pollution Timeline")


if results.empty:

    st.info(
        "No sensor timeline is available."
    )

else:

    available_sensors = sorted(
        results["sensor_id"].dropna().unique()
    )

    selected_sensor = st.selectbox(
        "Select Sensor",
        available_sensors,
    )

    sensor_data = results[
        results["sensor_id"] == selected_sensor
    ].copy()


    available_pollutants = sorted(
        sensor_data["pollutant"].dropna().unique()
    )

    timeline_pollutant = st.selectbox(
        "Select Sensor Pollutant",
        available_pollutants,
    )


    sensor_data = sensor_data[
        sensor_data["pollutant"]
        == timeline_pollutant
    ].copy()


    sensor_data = sensor_data.sort_values(
        "timestamp"
    )


    if not sensor_data.empty:

        fig = px.line(
            sensor_data,
            x="timestamp",
            y="value",
            title=(
                f"{timeline_pollutant.upper()} "
                f"Pollution Timeline"
            ),
            hover_data=[
                "station",
                "unit",
                "baseline_median",
                "spike_severity",
            ],
        )


        baseline_data = sensor_data.dropna(
            subset=["baseline_median"]
        )


        if not baseline_data.empty:

            fig.add_scatter(
                x=baseline_data["timestamp"],
                y=baseline_data["baseline_median"],
                mode="lines",
                name="Historical Median Baseline",
                line={
                    "dash": "dash",
                },
            )


        detected = sensor_data[
            sensor_data["temporal_spike"]
        ]


        if not detected.empty:

            fig.add_scatter(
                x=detected["timestamp"],
                y=detected["value"],
                mode="markers",
                name="Detected Pollution Spike",
                marker={
                    "size": 11,
                    "symbol": "diamond",
                },
            )


        fig.update_layout(
            template="plotly_white",
            hovermode="x unified",
            xaxis_title="Observation Time",
            yaxis_title="Measured Concentration",
        )


        render_plotly_chart(
            fig,
            use_container_width=True,
        )


# --------------------------------------------------
# DOWNLOAD RESULTS
# --------------------------------------------------

st.divider()

st.subheader("8. Export Detection Results")


st.download_button(
    "⬇️ Download All Temporal Analysis Results",
    data=results.to_csv(
        index=False
    ).encode("utf-8-sig"),
    file_name="aeropulse_temporal_spike_analysis.csv",
    mime="text/csv",
)


if not spikes.empty:

    st.download_button(
        "⬇️ Download Detected Pollution Spikes",
        data=spikes.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="aeropulse_detected_pollution_spikes.csv",
        mime="text/csv",
    )


# --------------------------------------------------
# EXPLANATION
# --------------------------------------------------

st.divider()

with st.expander(
    "How Temporal Pollution Spike Detection Works"
):

    st.markdown(
        """
        **1. Historical baseline**

        The previous observations are used to calculate
        a rolling median.

        **2. Median Absolute Deviation**

        MAD measures the historical variability of the sensor.

        **3. Percentage increase**

        The current measurement is compared with the
        historical median.

        **4. Robust Z-Score**

        This measures how unusual the current measurement
        is compared with historical variability.

        **5. Spike classification**

        The system classifies detected increases as
        Low, Medium or High severity.

        **6. Prevention of future-data leakage**

        The current observation and future observations
        are excluded from its historical baseline.

        A detected spike is a statistical signal, not
        automatically a confirmed pollution emergency.
        """
    )


st.caption(
    "AEROPULSE AI | Phase 5B | Temporal Pollution Spike Detection"
)
