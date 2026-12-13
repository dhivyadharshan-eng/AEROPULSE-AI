
import streamlit as st
from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe
import plotly.express as px

from modules.data_cleaning import clean_openaq_data

from modules.anomaly_detection import detect_anomalies

st.set_page_config(
    page_title="Anomaly Detection",
    page_icon="🚨",
    layout="wide"
)

st.title("🚨 Pollution Anomaly Detection")

st.caption(
    "Machine-learning-based detection of unusual air-quality readings."
)

df, report = clean_openaq_data()

if df.empty:
    st.warning("No validated observations available.")
    st.stop()

if st.button("Run Anomaly Detection", type="primary"):

    with st.spinner("Analyzing measurement patterns..."):

        anomalies = detect_anomalies(df)

    st.session_state["openaq_anomalies"] = anomalies

anomalies = st.session_state.get(
    "openaq_anomalies"
)

if anomalies is not None and not anomalies.empty:

    abnormal = anomalies[
        anomalies["anomaly"]
    ]

    a, b = st.columns(2)

    a.metric(
        "Total Analyzed",
        len(anomalies)
    )

    b.metric(
        "Unusual Observations",
        len(abnormal)
    )

    fig = px.scatter(
        anomalies,
        x="timestamp",
        y="value",
        color="anomaly_type",
        facet_col="pollutant",
        title="Normal vs Unusual Measurements",
        hover_data=["station", "sensor_id"]
    )

    render_plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Detected Anomalies")

    display_dataframe(
        abnormal,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "Download Anomaly Report",
        abnormal.to_csv(index=False),
        file_name="aeropulse_anomalies.csv",
        mime="text/csv"
    )

else:

    st.info(
        "Run anomaly detection to analyze unusual observations."
    )
