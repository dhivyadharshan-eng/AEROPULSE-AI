"""Phase 8C: time-aware anomaly intelligence."""
import streamlit as st
import plotly.express as px

from modules.openaq_preparation import (
    load_raw_openaq,
    prepare_openaq_observations,
)
from modules.anomaly_intelligence import analyze_anomaly_patterns
from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe

st.title("Anomaly Intelligence")
st.caption("Distinguish isolated unusual readings from repeated pollution elevation.")
st.info(
    "Uses real OpenAQ observations only. The analysis is read-only and "
    "does not modify stored measurements."
)

# Load and prepare data separately from Streamlit's control-flow calls.
# In particular, keep st.stop() outside the try block: Streamlit uses an
# internal stop exception to end a page run, and it must not be reported as
# an anomaly-analysis failure.
try:
    raw = load_raw_openaq()
    data = prepare_openaq_observations(raw)
except Exception as exc:
    st.error(
        "Unable to load or prepare OpenAQ observations for anomaly analysis. "
        f"{type(exc).__name__}: {exc}"
    )
    st.info(
        "Check the Live Air Quality page and Database Diagnostics page. "
        "Confirm that OpenAQ collection completed and that observations "
        "were saved to the OpenAQ database table."
    )
    st.stop()

if data.empty:
    st.warning("No validated OpenAQ observations are available.")
    st.info(
        "Anomaly Intelligence does not fetch data or use simulated readings. "
        "Open **Live Air Quality**, select the monitoring area and date range, "
        "then choose **Fetch Latest Data**. Return here after real OpenAQ "
        "observations have been stored. If collection reports zero records, "
        "check the OpenAQ API key and collection history in Database Diagnostics."
    )
    st.stop()

try:
    result = analyze_anomaly_patterns(data)
except Exception as exc:
    st.error(
        "Anomaly pattern analysis failed. "
        f"{type(exc).__name__}: {exc}"
    )
    st.stop()

if result.empty:
    st.warning(
        "OpenAQ observations were loaded, but none remained after validation. "
        "Review timestamp, sensor ID, pollutant and measurement-value quality."
    )
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric("Observations analysed", f"{len(result):,}")
c2.metric("Unusual readings", f"{int(result['anomaly_candidate'].sum()):,}")
c3.metric("Persistent elevated readings", f"{int(result['persistent_elevation'].sum()):,}")

candidates = result[result["anomaly_candidate"]].copy()
if candidates.empty:
    st.success(
        "No readings met the configured temporal anomaly criteria. "
        "This does not prove that all locations are pollution-free."
    )
else:
    candidates["timestamp"] = candidates["timestamp"].astype(str)
    fig = px.scatter(
        candidates,
        x="timestamp",
        y="value",
        color="pattern",
        hover_data=[
            "station", "pollutant", "unit", "baseline_median",
            "robust_z", "explanation",
        ],
        title="Detected unusual readings",
        labels={
            "timestamp": "Observation time",
            "value": "Measured concentration",
        },
    )
    render_plotly_chart(fig, use_container_width=True)
    display_dataframe(
        candidates[
            [
                "station", "pollutant", "value", "unit", "timestamp",
                "baseline_median", "robust_z", "increase_percent",
                "pattern", "explanation",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )
    st.download_button(
        "Download anomaly intelligence CSV",
        candidates.to_csv(index=False).encode("utf-8"),
        file_name="aeropulse_anomaly_intelligence.csv",
        mime="text/csv",
    )

with st.expander("Detection methodology"):
    st.markdown(
        "- Compares each reading only with earlier readings from the same sensor, pollutant and unit.\n"
        "- Uses a rolling median and median absolute deviation (MAD), with an IQR fallback when MAD is zero.\n"
        "- Requires both a robust deviation and a material increase over the baseline.\n"
        "- A candidate is labelled persistent only when at least two qualifying readings occur within the latest five available readings.\n"
        "- An isolated candidate is a verification prompt, not an emergency classification."
    )
