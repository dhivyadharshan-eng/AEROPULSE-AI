"""AEROPULSE AI: local air-quality analytics and simulated sensor console."""
import streamlit as st
import pandas as pd

from database.db import init_db, load_historical, load_simulated
from modules.data_ingestion import normalize_csv
from modules.iot_simulator import generate_readings, DEFAULT_STATIONS
from modules.hotspot_detection import rank_hotspots
from modules.trend_analysis import daily_trend
from modules.prediction import train_and_predict
from modules.alert_system import make_alerts
from modules.report_generator import report_csv

st.set_page_config(page_title="AEROPULSE AI", page_icon="🌬️", layout="wide")
init_db()
st.title("🌬️ AEROPULSE AI")
st.caption("Intelligent insights for cleaner air · Historical observations, simulated sensors and ML estimates are kept distinct.")
page = st.sidebar.radio("Workspace", ["Overview Dashboard", "Historical Data", "Simulated IoT Monitoring", "Pollution Hotspots", "Trend Analysis", "AI Predictions", "Pollution Map", "Alerts", "Reports", "Model Performance", "About Project"])

hist = load_historical()
sim = load_simulated()

def show_frame(frame):
    if frame.empty:
        st.info("No records yet. Upload a historical CSV or generate clearly labelled simulated readings.")
    else:
        st.dataframe(frame, use_container_width=True, hide_index=True)

if page == "Overview Dashboard":
    st.subheader("Historical observations")
    if hist.empty:
        st.info("Upload a real historical dataset in Historical Data. No historical or model metrics are preloaded.")
    else:
        a,b,c,d = st.columns(4)
        a.metric("Stations", hist.station.nunique())
        b.metric("Observations", len(hist))
        c.metric("Mean PM2.5", f"{hist.pm25.mean():.1f} µg/m³" if hist.pm25.notna().any() else "—")
        d.metric("PM2.5 high observations", int((hist.pm25 >= 60).sum()))
        st.line_chart(daily_trend(hist))
        st.caption("Historical data only · source provenance is retained per row.")
    st.subheader("Simulated sensor network")
    x,y = st.columns(2); x.metric("Virtual stations", sim.station.nunique() if not sim.empty else 0); y.metric("Latest simulated PM2.5", f"{sim.pm25.iloc[-1]:.1f} µg/m³" if not sim.empty else "—")
    st.warning("SIMULATED IoT DATA – NOT FROM PHYSICAL SENSORS")
    show_frame(sim.tail(10))
elif page == "Historical Data":
    st.subheader("Import and clean historical observations")
    upload=st.file_uploader("Choose a CSV dataset", type=["csv"])
    if upload:
        raw=pd.read_csv(upload); st.write("Column mapping", "Map your source columns to the standard fields. Only timestamp, station and PM2.5 are required.")
        mapping={}
        options=["(not available)"]+list(raw.columns)
        cols=st.columns(4)
        for key in ["timestamp","station","pm25","pm10","latitude","longitude","temperature","humidity"]:
            mapping[key]=cols[["timestamp","station","pm25","pm10","latitude","longitude","temperature","humidity"].index(key)%4].selectbox(key, options, index=(list(raw.columns).index(key) + 1 if key in raw.columns else 0), key="map_"+key)
        if st.button("Validate and import"):
            try:
                clean,issues=normalize_csv(raw,mapping)
                st.write(issues)
                if clean.empty: st.error("No valid rows after cleaning.")
                else:
                    from database.db import save_historical
                    added=save_historical(clean); st.success(f"Imported {added} valid historical observations. Duplicate rows were removed.")
                    st.dataframe(clean.head(50),use_container_width=True)
            except Exception as e: st.error(str(e))
    st.caption("Coordinates and optional measurements are retained when present. Cleaning never invents missing pollutant values.")
    show_frame(hist)
    if not hist.empty: st.download_button("Download cleaned historical CSV",report_csv(hist),"cleaned_historical.csv","text/csv")
elif page == "Simulated IoT Monitoring":
    st.warning("SIMULATED IoT DATA – NOT FROM PHYSICAL SENSORS")
    st.write("Generate a bounded batch of reproducible virtual readings. Start/stop are session controls; generation writes only to the separate simulated_readings table.")
    n=st.slider("Readings to generate",1,100,12); seed=st.number_input("Random seed",0,999999,42)
    if "sim_running" not in st.session_state: st.session_state.sim_running=False
    c1,c2,c3=st.columns(3)
    if c1.button("Start simulation"): st.session_state.sim_running=True
    if c2.button("Pause / resume"): st.session_state.sim_running=not st.session_state.sim_running
    if c3.button("Stop simulation"): st.session_state.sim_running=False
    st.write("Status:", "Running" if st.session_state.sim_running else "Stopped")
    if st.button("Generate and store readings"):
        from database.db import save_simulated
        batch=generate_readings(n,seed=seed); save_simulated(batch); st.success(f"Stored {len(batch)} simulated readings.")
        sim=load_simulated()
    show_frame(sim.tail(100))
elif page == "Pollution Hotspots":
    st.subheader("Station-level recurring pollution ranking")
    st.caption("Ranks stations by historical mean and frequency at or above the configurable PM2.5 threshold. Geographical precision depends on source coordinates.")
    th=st.number_input("High PM2.5 threshold (µg/m³)",0.0,1000.0,60.0)
    hot=rank_hotspots(hist,th); show_frame(hot)
    if not hot.empty and {"latitude","longitude"}.issubset(hot.columns):
        mapped=hot.dropna(subset=["latitude","longitude"])
        if not mapped.empty: st.map(mapped.rename(columns={"latitude":"lat","longitude":"lon"})[["lat","lon"]])
elif page == "Trend Analysis":
    if hist.empty: st.info("Import historical observations to explore trends.")
    else:
        station=st.selectbox("Station",["All"]+sorted(hist.station.dropna().unique().tolist()))
        view=hist if station=="All" else hist[hist.station==station]
        pollutant=st.selectbox("Pollutant",[c for c in ["pm25","pm10"] if c in view and view[c].notna().any()])
        frame=daily_trend(view,pollutant)
        st.line_chart(frame)
        st.caption(f"Daily mean {pollutant.upper()} computed from available historical observations; no unsupported causal interpretation is inferred.")
        st.write("Monthly means"); st.line_chart(view.set_index("timestamp").resample("MS")[pollutant].mean().dropna())
        if {"temperature","humidity"}.issubset(view.columns): st.scatter_chart(view,x="temperature",y=pollutant,color="humidity")
elif page == "AI Predictions":
    st.subheader("Leakage-safe next-day estimates")
    st.caption("Models train only on historical uploaded records. Chronological holdout scores appear only when data supports evaluation. Predictions are estimates, not official forecasts.")
    if hist.empty: st.info("Upload historical real-world observations before training. Sample and simulated records are never used as historical training data.")
    else:
        station=st.selectbox("Monitoring station",sorted(hist.station.dropna().unique().tolist()))
        threshold=st.number_input("High PM2.5 classification threshold (µg/m³)",0.0,1000.0,60.0)
        try:
            result=train_and_predict(hist[hist.station==station],threshold)
            if result:
                st.metric("Next-day PM2.5 estimate",f"{result['prediction']:.1f} µg/m³")
                st.metric("High-PM2.5 probability",f"{result['probability']:.1%}" if result['probability'] is not None else "Unavailable")
                st.write("Regression model",result["regressor"]); st.write("Metrics",result["metrics"])
            else: st.warning("Not enough consecutive historical observations to train and validate. Provide a longer station history.")
        except Exception as e: st.error(f"Training could not be completed: {e}")
elif page == "Pollution Map":
    geo=hist.dropna(subset=["latitude","longitude"]) if not hist.empty and {"latitude","longitude"}.issubset(hist.columns) else pd.DataFrame()
    if geo.empty: st.info("Map points require latitude and longitude from the uploaded dataset. No locations are fabricated.")
    else:
        latest=geo.sort_values("timestamp").groupby("station").tail(1)
        st.map(latest.rename(columns={"latitude":"lat","longitude":"lon"})[["lat","lon"]]); st.dataframe(latest[["station","timestamp","pm25","pm10"]],use_container_width=True)
    st.warning("Historical station points only. Simulated stations remain visibly separate in the simulator view.")
elif page == "Alerts":
    threshold=st.number_input("PM2.5 alert threshold (µg/m³)",0.0,1000.0,60.0)
    a=make_alerts(hist,threshold,"Historical observation")
    b=make_alerts(sim,threshold,"Simulated sensor")
    show_frame(pd.concat([a,b],ignore_index=True))
    st.caption("Alerts are analytical indicators, not emergency notifications.")
elif page == "Reports":
    st.subheader("Export source-labelled records")
    source=st.radio("Report data",["Historical observations","Simulated readings"])
    df=hist if source.startswith("Historical") else sim
    if not df.empty: st.download_button("Download CSV report",report_csv(df),"aeropulse_report.csv","text/csv")
    else: st.info("No records available for this report.")
    st.caption("Predictions are shown in the AI Predictions page with their metrics and are not silently merged into observation reports.")
elif page == "Model Performance":
    st.info("Evaluation is computed on demand from historical observations only. Open AI Predictions and select a station to view chronological holdout metrics.")
    st.write("Reported metrics are derived from your uploaded data. No pretrained model or fabricated score is bundled.")
else:
    st.subheader("About AEROPULSE AI")
    st.write("A local, software-only environmental intelligence demonstration combining user-supplied historical data, a structured virtual sensor network, station-level hotspot analytics, trend exploration, and leakage-safe time-series ML.")
    st.markdown("**Data classes**\n- Historical: uploaded real-world source data, preserving provenance.\n- Simulated: generated virtual sensor readings, stored separately.\n- Predicted: model estimates generated from historical station sequences.")
    st.caption("Limitations: models need sufficient consecutive station observations; mapping needs source coordinates; results depend on data coverage, quality, units and time alignment.")
