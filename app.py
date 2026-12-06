"""AEROPULSE AI: local air-quality analytics and simulated sensor console."""
import streamlit as st
import pandas as pd
import plotly.express as px

from database.db import (init_db, load_historical, load_simulated, list_upload_batches,
                         remove_upload_batch, remove_all_upload_batches, save_uploaded_historical)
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

POLLUTANT_COLORS={"PM2.5":"#1f77b4","PM10":"#e67e22"}

def show_trend_chart(frame, pollutant, title, caption, *, x_title="Date"):
    if frame.empty:
        st.info("No observations are available for this chart yet.")
        return
    y_title=f"{pollutant.upper()} concentration (µg/m³)"
    chart=px.line(frame.reset_index(),x="timestamp",y=pollutant,title=title,
                  labels={"timestamp":x_title,pollutant:y_title},
                  color_discrete_sequence=[POLLUTANT_COLORS.get(pollutant.upper(),"#1f77b4")],
                  markers=True)
    chart.update_traces(name=pollutant.upper(),hovertemplate="%{x|%b %d, %Y}<br>"+y_title+": %{y:.1f}<extra></extra>")
    chart.update_layout(legend_title_text="Measure",hovermode="x unified",margin=dict(l=20,r=20,t=60,b=20))
    chart.update_xaxes(title=x_title)
    chart.update_yaxes(title=y_title,rangemode="tozero")
    st.plotly_chart(chart,use_container_width=True)
    st.caption(caption)

def show_scatter_chart(frame, pollutant):
    points=frame.dropna(subset=["temperature","humidity",pollutant])
    if points.empty:
        st.info("Temperature, humidity and pollutant readings must all be present to show this comparison.")
        return
    chart=px.scatter(points,x="temperature",y=pollutant,color="humidity",hover_name="station",
                     hover_data={"timestamp":True,"temperature":":.1f","humidity":":.1f",pollutant:":.1f"},
                     color_continuous_scale="Viridis",title=f"{pollutant.upper()} by temperature and humidity",
                     labels={"temperature":"Temperature (°C)",pollutant:f"{pollutant.upper()} (µg/m³)","humidity":"Humidity (%)"})
    chart.update_layout(coloraxis_colorbar_title="Humidity (%)",margin=dict(l=20,r=20,t=60,b=20))
    st.plotly_chart(chart,use_container_width=True)
    st.caption("Each point is one historical observation. Colour shows relative humidity; the pattern does not imply causation.")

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
        trend=daily_trend(hist)
        show_trend_chart(trend,"pm25","Daily mean PM2.5 across historical observations","Each point is the average PM2.5 measurement on that day. Higher values mean more fine-particle pollution. Historical uploads only.")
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
                    result=save_uploaded_historical(clean,upload.name); st.success(f"Imported {result['records']} new observations from {upload.name}. Duplicate rows were skipped.")
                    st.dataframe(clean.head(50),use_container_width=True)
                    st.rerun()
            except Exception as e: st.error(str(e))
    st.caption("Coordinates and optional measurements are retained when present. Cleaning never invents missing pollutant values.")
    show_frame(hist)
    if not hist.empty: st.download_button("Download cleaned historical CSV",report_csv(hist),"cleaned_historical.csv","text/csv")
    st.divider()
    st.subheader("Manage uploaded files")
    batches=list_upload_batches()
    if batches.empty:
        st.info("No tracked uploaded files yet. Built-in and simulated data are never listed here.")
    else:
        display=batches.copy()
        display["Imported records"]=display.record_count
        display["Imported at"]=pd.to_datetime(display.imported_at,utc=True,errors="coerce").dt.strftime("%Y-%m-%d %H:%M UTC")
        st.dataframe(display[["filename","Imported records","Imported at"]].rename(columns={"filename":"Uploaded file"}),use_container_width=True,hide_index=True)
        labels={f"{row.filename} · {row.record_count} records · {row.upload_id[:8]}":row.upload_id for row in batches.itertuples(index=False)}
        selected=st.selectbox("Choose an uploaded file to remove",list(labels),key="remove_upload_choice")
        selected_batch=batches[batches.upload_id==labels[selected]].iloc[0]
        st.caption(f"Removing this file will delete {int(selected_batch.record_count)} imported historical records associated with it.")
        if st.checkbox("I understand this file and its associated records will be deleted",key="confirm_remove_one"):
            if st.button("Remove selected uploaded file",type="secondary"):
                removed=remove_upload_batch(labels[selected])
                st.success(f"Removed {removed['files']} file and {removed['records']} associated historical records.")
                st.rerun()
        total_records=int(batches.record_count.sum())
        st.warning(f"Delete all {len(batches)} uploaded files and their {total_records} associated historical records.")
        if st.checkbox("I understand all uploaded files and their imported records will be deleted",key="confirm_remove_all"):
            if st.button("Delete all uploaded files",type="secondary"):
                removed=remove_all_upload_batches()
                st.success(f"Removed {removed['files']} files and {removed['records']} associated historical records.")
                st.rerun()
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
        if not mapped.empty:
            st.subheader("Locations of ranked monitoring stations")
            st.map(mapped.rename(columns={"latitude":"lat","longitude":"lon"})[["lat","lon"]])
            st.caption("Map markers use the average coordinates reported for each station. Ranking reflects historical PM2.5 measurements, not geographic coverage.")
elif page == "Trend Analysis":
    if hist.empty: st.info("Import historical observations to explore trends.")
    else:
        station=st.selectbox("Station",["All"]+sorted(hist.station.dropna().unique().tolist()))
        view=hist if station=="All" else hist[hist.station==station]
        pollutant=st.selectbox("Pollutant",[c for c in ["pm25","pm10"] if c in view and view[c].notna().any()])
        frame=daily_trend(view,pollutant)
        show_trend_chart(frame,pollutant,f"Daily mean {pollutant.upper()} — {station}",f"Each point is the daily average {pollutant.upper()} concentration from historical observations. A rising line means measured concentration increased; it does not identify a cause.")
        st.subheader("Monthly comparison")
        monthly=view.set_index("timestamp").resample("MS")[pollutant].mean().dropna().to_frame(pollutant)
        show_trend_chart(monthly,pollutant,f"Monthly mean {pollutant.upper()} — {station}","Each point is the monthly average concentration, calculated from the available historical observations.",x_title="Month")
        if {"temperature","humidity"}.issubset(view.columns): show_scatter_chart(view,pollutant)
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
        st.subheader("Latest available reading at each historical station")
        st.map(latest.rename(columns={"latitude":"lat","longitude":"lon"})[["lat","lon"]]); st.dataframe(latest[["station","timestamp","pm25","pm10"]],use_container_width=True)
        st.caption("Each marker is positioned from the uploaded coordinates. The table gives the latest available PM2.5 and PM10 readings by station.")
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
