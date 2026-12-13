
"""AEROPULSE AI — Phase 5A
Persistent Intelligent Anomaly Alert Center.
"""

import streamlit as st
from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe
import pandas as pd
import plotly.express as px

from modules.data_cleaning import clean_openaq_data
from modules.anomaly_detection import detect_anomalies

from modules.anomaly_alerts import (
    initialize_alert_table,
    sync_anomaly_alerts,
    load_alerts,
    update_alert_status,
    get_alert_statistics,
)


st.set_page_config(
    page_title="Intelligent Alert Center | AEROPULSE AI",
    page_icon="🚨",
    layout="wide",
)

initialize_alert_table()

st.title("🚨 Intelligent Anomaly Alert Center")

st.caption(
    "Phase 5A — Persistent monitoring, anomaly alerts "
    "and alert lifecycle management."
)

st.info(
    "This dashboard uses real OpenAQ observations. "
    "It does not modify original measurements or mix "
    "simulated IoT data with real observations."
)


# --------------------------------------------------
# DATA LOADING
# --------------------------------------------------

@st.cache_data(ttl=60)
def get_clean_data():

    df, report = clean_openaq_data()

    return df, report


try:

    with st.spinner("Loading validated OpenAQ observations..."):

        df, report = get_clean_data()

except Exception as error:

    st.error(f"Could not load OpenAQ data: {error}")
    st.stop()


if df is None or df.empty:

    st.warning(
        "No validated OpenAQ observations are available."
    )

    st.stop()


# --------------------------------------------------
# DETECTION
# --------------------------------------------------

st.subheader("1. Anomaly Detection")

st.metric(
    "Validated OpenAQ Observations",
    f"{len(df):,}",
)

if st.button(
    "Run Detection and Generate Alerts",
    type="primary",
):

    try:

        with st.spinner(
            "Analyzing observations and saving new alerts..."
        ):

            anomalies = detect_anomalies(df)

            result = sync_anomaly_alerts(anomalies)

        st.session_state["phase5a_sync_result"] = result

        st.success(
            f"Detection completed. "
            f"{result['inserted']} new alerts saved; "
            f"{result['duplicates']} duplicates skipped."
        )

    except Exception as error:

        st.error(f"Alert generation failed: {error}")


last_result = st.session_state.get(
    "phase5a_sync_result"
)

if last_result:

    st.caption(
        f"Last run: {last_result['detected']} anomalies detected."
    )


# --------------------------------------------------
# STATISTICS
# --------------------------------------------------

st.divider()

st.subheader("2. Alert Statistics")

stats = get_alert_statistics()

a, b, c, d, e = st.columns(5)

a.metric("Total Alerts", int(stats["total"]))
b.metric("Open", int(stats["open_alerts"]))
c.metric("Acknowledged", int(stats["acknowledged"]))
d.metric("Resolved", int(stats["resolved"]))
e.metric("Active High Severity", int(stats["active_high"]))


# --------------------------------------------------
# ALERT VISUALIZATION
# --------------------------------------------------

st.divider()

st.subheader("3. Alert Overview")

all_alerts = load_alerts(
    status="All",
    limit=20000,
)

if all_alerts.empty:

    st.info(
        "No persistent alerts exist yet. "
        "Run anomaly detection to generate alerts."
    )

else:

    severity_data = (
        all_alerts.groupby("severity")
        .size()
        .reset_index(name="count")
    )

    fig = px.bar(
        severity_data,
        x="severity",
        y="count",
        color="severity",
        title="Alert Distribution by Severity",
    )

    render_plotly_chart(
        fig,
        use_container_width=True,
    )

    status_data = (
        all_alerts.groupby("status")
        .size()
        .reset_index(name="count")
    )

    fig = px.pie(
        status_data,
        names="status",
        values="count",
        hole=0.45,
        title="Alert Lifecycle Distribution",
    )

    render_plotly_chart(
        fig,
        use_container_width=True,
    )


# --------------------------------------------------
# FILTERS
# --------------------------------------------------

st.divider()

st.subheader("4. Alert History")

selected_status = st.selectbox(
    "Filter by Status",
    ["All", "Open", "Acknowledged", "Resolved"],
)

selected_severity = st.multiselect(
    "Filter by Severity",
    ["High", "Medium", "Low"],
    default=["High", "Medium", "Low"],
)

alerts = load_alerts(
    status=selected_status,
    limit=20000,
)

if not alerts.empty:

    alerts = alerts[
        alerts["severity"].isin(selected_severity)
    ].copy()

    st.metric(
        "Matching Alerts",
        len(alerts),
    )

    display_dataframe(
        alerts,
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        "Download Alert History CSV",
        alerts.to_csv(index=False).encode("utf-8"),
        file_name="aeropulse_phase5_alert_history.csv",
        mime="text/csv",
    )

else:

    st.info("No alerts match the selected filters.")


# --------------------------------------------------
# ALERT LIFECYCLE MANAGEMENT
# --------------------------------------------------

st.divider()

st.subheader("5. Manage Alerts")

actionable = all_alerts[
    all_alerts["status"] != "Resolved"
].copy()

if actionable.empty:

    st.success("There are no unresolved alerts.")

else:

    actionable["display"] = actionable.apply(
        lambda row: (
            f"#{row['alert_id']} | "
            f"{row['station']} | "
            f"{row['pollutant'].upper()} | "
            f"{row['severity']} | "
            f"{row['status']}"
        ),
        axis=1,
    )

    selected_alert = st.selectbox(
        "Select an alert",
        actionable["alert_id"].tolist(),
        format_func=lambda alert_id: actionable.loc[
            actionable["alert_id"] == alert_id,
            "display",
        ].iloc[0],
    )

    current = actionable[
        actionable["alert_id"] == selected_alert
    ].iloc[0]

    st.write(
        f"**Observation:** {current['measurement']} "
        f"{current['unit']}"
    )

    st.write(
        f"**Detection method:** {current['anomaly_type']}"
    )

    st.write(
        f"**Observation time:** {current['observation_timestamp']}"
    )

    new_status = st.selectbox(
        "Update alert status",
        ["Acknowledged", "Resolved"],
    )

    if st.button("Save Alert Status"):

        try:

            update_alert_status(
                selected_alert,
                new_status,
            )

            st.success(
                f"Alert #{selected_alert} updated to {new_status}."
            )

            st.rerun()

        except Exception as error:

            st.error(str(error))


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "AEROPULSE AI | Phase 5A | Intelligent Alert Center"
)

st.warning(
    "An anomaly is a statistically unusual measurement, "
    "not automatically a confirmed pollution emergency. "
    "Verify the original observation before taking action."
)
