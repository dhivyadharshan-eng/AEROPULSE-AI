
"""AEROPULSE AI — Phase 4D Anomaly Detection Dashboard."""

import streamlit as st
from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe
import plotly.express as px
import pandas as pd

from modules.data_cleaning import clean_openaq_data

from modules.anomaly_detection import (
    detect_anomalies,
    get_anomaly_summary,
)


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Anomaly Detection",
    page_icon="🚨",
    layout="wide",
)

st.title("🚨 Pollution Anomaly Detection")

st.caption(
    "Advanced statistical and machine-learning detection "
    "of unusual real-world air-quality observations."
)

st.info(
    "Analysis uses validated OpenAQ observations. "
    "Original database records are not modified."
)


# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

try:

    df, report = clean_openaq_data()

except Exception as error:

    st.error(f"Data loading failed: {error}")
    st.stop()


if df is None or df.empty:

    st.warning("No validated observations available.")
    st.stop()


st.subheader("1. Data Availability")

c1, c2, c3 = st.columns(3)

c1.metric(
    "Validated Observations",
    f"{len(df):,}",
)

c2.metric(
    "Monitoring Sensors",
    f"{df['sensor_id'].nunique():,}",
)

c3.metric(
    "Pollutants Monitored",
    f"{df['pollutant'].nunique():,}",
)


# --------------------------------------------------
# DETECTION METHODS
# --------------------------------------------------

with st.expander("Detection Methodology", expanded=False):

    st.markdown(
        """
        **IQR Detection**

        Identifies measurements outside the statistical
        interquartile range.

        **Robust Z-Score**

        Identifies unusual measurements using median
        and median absolute deviation.

        **Isolation Forest**

        Uses an ensemble machine-learning algorithm
        to identify isolated measurements.

        **Severity Classification**

        Flags unusual measurements as Low, Medium or High
        according to robust Z-Score magnitude.
        """
    )


# --------------------------------------------------
# RUN DETECTION
# --------------------------------------------------

if st.button(
    "Run Advanced Anomaly Detection",
    type="primary",
):

    try:

        with st.spinner(
            "Running statistical and machine-learning analysis..."
        ):

            anomalies = detect_anomalies(df)

            st.session_state["openaq_anomalies"] = anomalies

    except Exception as error:

        st.error(
            f"Anomaly detection failed: {error}"
        )
        st.stop()


anomalies = st.session_state.get(
    "openaq_anomalies"
)


if anomalies is None:

    st.info(
        "Click Run Advanced Anomaly Detection to begin."
    )
    st.stop()


if anomalies.empty:

    st.warning(
        "No usable observations were available for anomaly analysis."
    )
    st.stop()


# --------------------------------------------------
# ANOMALY METRICS
# --------------------------------------------------

abnormal = anomalies[
    anomalies["anomaly"].fillna(False)
].copy()

total = len(anomalies)

abnormal_count = len(abnormal)

normal_count = total - abnormal_count

percentage = (
    abnormal_count / total * 100
    if total else 0
)

high_count = int(
    (abnormal["severity"] == "High").sum()
)

medium_count = int(
    (abnormal["severity"] == "Medium").sum()
)

low_count = int(
    (abnormal["severity"] == "Low").sum()
)


st.divider()

st.subheader("2. Anomaly Detection Results")

a, b, c, d = st.columns(4)

a.metric(
    "Total Analyzed",
    f"{total:,}",
)

b.metric(
    "Unusual Observations",
    f"{abnormal_count:,}",
)

c.metric(
    "Normal Observations",
    f"{normal_count:,}",
)

d.metric(
    "Anomaly Percentage",
    f"{percentage:.2f}%",
)


# --------------------------------------------------
# SEVERITY
# --------------------------------------------------

st.subheader("3. Anomaly Severity")

s1, s2, s3 = st.columns(3)

s1.metric("High Severity", high_count)
s2.metric("Medium Severity", medium_count)
s3.metric("Low Severity", low_count)

if abnormal_count > 0:

    severity_data = pd.DataFrame({
        "Severity": ["High", "Medium", "Low"],
        "Count": [
            high_count,
            medium_count,
            low_count,
        ],
    })

    fig = px.pie(
        severity_data,
        names="Severity",
        values="Count",
        hole=0.45,
        title="Anomaly Severity Distribution",
    )

    render_plotly_chart(
        fig,
        use_container_width=True,
    )

else:

    st.success(
        "No unusual observations were detected."
    )


# --------------------------------------------------
# FILTERS
# --------------------------------------------------

st.divider()

st.subheader("4. Filter Anomaly Results")

pollutants = sorted(
    anomalies["pollutant"].dropna().unique().tolist()
)

selected_pollutants = st.multiselect(
    "Pollutants",
    pollutants,
    default=pollutants,
)

severities = ["High", "Medium", "Low"]

selected_severities = st.multiselect(
    "Severity",
    severities,
    default=severities,
)

methods = [
    "IQR",
    "Robust Z-Score",
    "Isolation Forest",
]

selected_methods = st.multiselect(
    "Detection Method",
    methods,
    default=methods,
)


filtered = abnormal[
    abnormal["pollutant"].isin(selected_pollutants)
    & abnormal["severity"].isin(selected_severities)
].copy()


if selected_methods:

    method_mask = pd.Series(
        False,
        index=filtered.index,
    )

    if "IQR" in selected_methods:
        method_mask |= filtered["iqr_anomaly"]

    if "Robust Z-Score" in selected_methods:
        method_mask |= filtered["robust_z_anomaly"]

    if "Isolation Forest" in selected_methods:
        method_mask |= filtered["isolation_forest_anomaly"]

    filtered = filtered[method_mask].copy()

else:

    filtered = filtered.iloc[0:0].copy()


st.metric(
    "Filtered Anomalies",
    f"{len(filtered):,}",
)


# --------------------------------------------------
# ANOMALY TABLE
# --------------------------------------------------

st.subheader("5. Detected Anomalies")

if filtered.empty:

    st.info(
        "No anomalies match the selected filters."
    )

else:

    display_dataframe(
        filtered,
        use_container_width=True,
        hide_index=True,
    )


# --------------------------------------------------
# TIMELINE
# --------------------------------------------------

st.divider()

st.subheader("6. Pollution Anomaly Timeline")

selected_pollutant = st.selectbox(
    "Choose Pollutant",
    pollutants,
)

timeline = anomalies[
    anomalies["pollutant"] == selected_pollutant
].copy()

timeline["Observation Type"] = timeline[
    "anomaly"
].map({
    True: "Anomaly",
    False: "Normal",
})

fig = px.scatter(
    timeline,
    x="timestamp",
    y="value",
    color="Observation Type",
    hover_data=[
        "station",
        "sensor_id",
        "severity",
        "anomaly_type",
    ],
    title=f"{selected_pollutant.upper()} — Anomaly Timeline",
)

render_plotly_chart(
    fig,
    use_container_width=True,
)


# --------------------------------------------------
# POLLUTANT SUMMARY
# --------------------------------------------------

st.divider()

st.subheader("7. Pollutant-wise Anomaly Analysis")

summary = get_anomaly_summary(anomalies)

if not summary.empty:

    display_dataframe(
        summary,
        use_container_width=True,
        hide_index=True,
    )

    fig = px.bar(
        summary,
        x="pollutant",
        y="anomaly_count",
        title="Anomalies by Pollutant",
        labels={
            "pollutant": "Pollutant",
            "anomaly_count": "Anomaly Count",
        },
    )

    render_plotly_chart(
        fig,
        use_container_width=True,
    )


# --------------------------------------------------
# DOWNLOAD REPORTS
# --------------------------------------------------

st.divider()

st.subheader("8. Download Reports")

st.download_button(
    "Download Complete Analysis CSV",
    data=anomalies.to_csv(index=False).encode("utf-8"),
    file_name="aeropulse_phase4d_complete_analysis.csv",
    mime="text/csv",
)

st.download_button(
    "Download Anomaly Report CSV",
    data=abnormal.to_csv(index=False).encode("utf-8"),
    file_name="aeropulse_phase4d_anomalies.csv",
    mime="text/csv",
)

st.download_button(
    "Download Filtered Anomalies CSV",
    data=filtered.to_csv(index=False).encode("utf-8"),
    file_name="aeropulse_phase4d_filtered_anomalies.csv",
    mime="text/csv",
)

if not summary.empty:

    st.download_button(
        "Download Pollutant Summary CSV",
        data=summary.to_csv(index=False).encode("utf-8"),
        file_name="aeropulse_phase4d_pollutant_summary.csv",
        mime="text/csv",
    )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "AEROPULSE AI | Phase 4D | Advanced Anomaly Detection | "
    "Real OpenAQ Observations"
)

st.warning(
    "Statistical anomalies are unusual measurements, not "
    "automatically confirmed sensor faults or health emergencies. "
    "Verify flagged observations before taking action."
)
