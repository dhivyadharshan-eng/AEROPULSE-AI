"""Phase 8E: evidence-grounded decision support."""
import streamlit as st
from modules.openaq_preparation import load_raw_openaq, prepare_openaq_observations
from modules.pollution_intelligence import analyze_pollution_intelligence
from modules.anomaly_intelligence import analyze_anomaly_patterns
from modules.intelligent_alerts import build_intelligent_alerts
from modules.decision_support import build_decision_support
from modules.table_style import display_dataframe

st.title("Decision Support")
st.caption("Translate measured patterns into practical, evidence-linked next steps.")
st.info("Recommendations are generated from available station comparisons and anomaly evidence; they do not infer pollution sources.")
role = st.selectbox("Audience", ["Residents", "Institutions", "Researchers"])
try:
    raw = load_raw_openaq()
    if raw.empty:
        st.warning("No real OpenAQ observations are available for decision support.")
        st.stop()
    hotspots = analyze_pollution_intelligence(raw)["stations"]
    observations = prepare_openaq_observations(raw)
    patterns = analyze_anomaly_patterns(observations)
    alerts = build_intelligent_alerts(patterns)
    recommendations = build_decision_support(hotspots, alerts, role)
    display_dataframe(recommendations, use_container_width=True, hide_index=True)
    st.download_button("Download decision-support actions",
                       recommendations.to_csv(index=False).encode("utf-8"),
                       file_name="aeropulse_decision_support.csv", mime="text/csv")
except Exception as exc:
    st.error(f"Decision support could not be generated: {exc}")
with st.expander("Evidence and limitations"):
    st.markdown(
        "- Each action includes its supporting station or anomaly evidence.\n"
        "- Recommendations are operational prompts, not proof of a pollution source.\n"
        "- Sparse station coverage, stale observations and inconsistent units can limit conclusions.\n"
        "- Residents should use current local authority air-quality guidance for personal decisions."
    )
