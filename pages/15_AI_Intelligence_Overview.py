"""Phase 8F: AI Intelligence overview, embedded within the existing page."""
import streamlit as st
from modules.openaq_preparation import load_raw_openaq
from modules.pollution_intelligence import analyze_pollution_intelligence

st.title("AI Intelligence Overview")
st.caption("A single view of forecasts, hotspots, unusual patterns and evidence-backed actions.")
try:
    raw = load_raw_openaq()
    if raw is None or raw.empty:
        st.warning("No real OpenAQ observations are currently available. Intelligence indicators will appear when data is available.")
        st.stop()
    result = analyze_pollution_intelligence(raw)
    stations = result["stations"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("OpenAQ observations", f"{len(raw):,}")
    c2.metric("Monitoring stations", f"{raw['station'].nunique() if 'station' in raw else raw['sensor_id'].nunique():,}")
    c3.metric("Pollutants", f"{raw['pollutant'].nunique():,}")
    c4.metric("Relative hotspots", f"{int(stations['relative_hotspot'].sum()) if not stations.empty else 0:,}")
    st.subheader("Intelligence modules")
    st.markdown(
        "- **AI Forecasting:** multi-day experimental estimates and holdout performance.\n"
        "- **Pollution Intelligence:** station comparisons, hotspot signals and trends.\n"
        "- **Anomaly Intelligence:** time-aware detection that separates isolated spikes from persistent elevation.\n"
        "- **Intelligent Alerts:** severity, evidence, comparison and recommended follow-up.\n"
        "- **Decision Support:** role-oriented actions for residents, institutions and researchers."
    )
    st.info("Data integrity: the current intelligence workflow uses real OpenAQ observations. Historical uploads and simulated IoT data remain separate.")
except Exception as exc:
    st.error(f"AI overview could not be loaded: {exc}")
