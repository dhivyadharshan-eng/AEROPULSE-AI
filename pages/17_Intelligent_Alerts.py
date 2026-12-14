"""Phase 8D: explainable intelligent alerts."""
import streamlit as st
from modules.openaq_preparation import load_raw_openaq, prepare_openaq_observations
from modules.anomaly_intelligence import analyze_anomaly_patterns
from modules.intelligent_alerts import build_intelligent_alerts
from modules.table_style import display_dataframe

st.title("Intelligent Alerts")
st.caption("Evidence-based notifications with severity, comparisons and recommended follow-up.")
st.info("Alerts are generated from real OpenAQ observations and are not official emergency warnings.")
try:
    data = prepare_openaq_observations(load_raw_openaq())
    patterns = analyze_anomaly_patterns(data)
    alerts = build_intelligent_alerts(patterns)
except Exception as exc:
    st.error(f"Alert generation failed: {exc}")
    st.stop()

if alerts.empty:
    st.success("No readings currently meet the configured alert criteria.")
    st.caption("Absence of an alert may reflect missing or insufficient station data.")
else:
    a, b, c = st.columns(3)
    a.metric("Alerts", len(alerts))
    b.metric("Persistent", int((alerts["pattern"] == "Persistent elevation").sum()))
    c.metric("High severity", int((alerts["severity"] == "High").sum()))
    severity = st.selectbox("Severity", ["All", "High", "Medium", "Review"])
    view = alerts if severity == "All" else alerts[alerts["severity"] == severity]
    display_dataframe(view, use_container_width=True, hide_index=True)
    st.download_button("Download intelligent alerts CSV", view.to_csv(index=False).encode("utf-8"),
                       file_name="aeropulse_intelligent_alerts.csv", mime="text/csv")
with st.expander("Severity and action rules"):
    st.markdown(
        "- **High:** repeated elevation with a very strong robust deviation.\n"
        "- **Medium:** repeated elevation or a very strong isolated deviation.\n"
        "- **Review:** an isolated unusual reading that should be verified.\n"
        "- Recommended actions focus on checking follow-up readings, sensor quality and nearby stations. No source or health outcome is inferred."
    )
