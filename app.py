
"""AEROPULSE AI
Air-quality analytics, virtual IoT monitoring and machine-learning insights.

Data sources are deliberately kept separate:
1. Historical: user-uploaded observations.
2. Simulated: software-generated virtual sensor readings.
3. Predicted: model estimates trained on historical observations.
"""

import streamlit as st
import pandas as pd
import plotly.express as px

from database.db import (
    init_db,
    load_historical,
    load_simulated,
    list_upload_batches,
    remove_upload_batch,
    remove_all_upload_batches,
    save_uploaded_historical,
    save_simulated,
)

from modules.data_ingestion import normalize_csv
from modules.iot_simulator import generate_readings
from modules.hotspot_detection import rank_hotspots
from modules.trend_analysis import daily_trend
from modules.prediction import train_and_predict
from modules.alert_system import make_alerts
from modules.report_generator import report_csv


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="AEROPULSE AI",
    page_icon="🌬️",
    layout="wide",
)

init_db()

PAGES = [
    "Overview Dashboard",
    "Historical Data",
    "Simulated IoT Monitoring",
    "Simulation Trends & Map",
    "Pollution Hotspots",
    "Trend Analysis",
    "AI Predictions",
    "Pollution Map",
    "Alerts",
    "Reports",
    "Model Performance",
    "Real Air Quality",
    "Data Quality",
    "Exploratory Analysis",
    "AI Prediction",
    "Anomaly Detection",
    "About Project",
]

st.sidebar.title("🌬️ AEROPULSE AI")
st.sidebar.caption("Environmental Intelligence Platform")

page = st.sidebar.radio("Workspace", PAGES)

st.title("🌬️ AEROPULSE AI")
st.caption(
    "Air-quality monitoring, virtual sensor simulation, "
    "pollution analytics and machine-learning insights."
)


# ============================================================
# LOAD DATA
# ============================================================

@st.cache_data(ttl=5)
def get_data():
    historical = load_historical()
    simulated = load_simulated()

    return historical, simulated


hist, sim = get_data()


def refresh_data():
    """Reload the database data after an operation."""
    st.cache_data.clear()
    st.rerun()


# ============================================================
# COMMON HELPERS
# ============================================================

POLLUTANT_LABELS = {
    "pm25": "PM2.5",
    "pm10": "PM10",
}

POLLUTANT_COLORS = {
    "pm25": "#2563eb",
    "pm10": "#ea580c",
}


def show_frame(frame, message="No records available."):
    """Display a dataframe safely."""

    if frame is None or frame.empty:
        st.info(message)
        return

    st.dataframe(
        frame,
        use_container_width=True,
        hide_index=True,
    )


def prepare_data(frame):
    """Return a copy with a consistently parsed timestamp column."""

    if frame is None or frame.empty:
        return pd.DataFrame()

    result = frame.copy()

    if "timestamp" in result.columns:
        result["timestamp"] = pd.to_datetime(
            result["timestamp"],
            errors="coerce",
            utc=True,
        )

        result = result.dropna(subset=["timestamp"])

    return result


def available_pollutants(frame):
    """Find pollutant columns that contain usable values."""

    if frame is None or frame.empty:
        return []

    return [
        column
        for column in ["pm25", "pm10"]
        if column in frame.columns and frame[column].notna().any()
    ]


def pollutant_name(pollutant):
    return POLLUTANT_LABELS.get(pollutant, pollutant.upper())


def pollutant_unit(pollutant):
    return f"{pollutant_name(pollutant)} concentration (µg/m³)"


def show_trend_chart(
    frame,
    pollutant,
    title,
    explanation,
    x_title="Date",
):
    """Create a clearly labelled line chart."""

    if frame is None or frame.empty:
        st.info("There are not enough observations to display this chart.")
        return

    chart_data = frame.reset_index()

    if "timestamp" not in chart_data.columns:
        chart_data = chart_data.rename(
            columns={chart_data.columns[0]: "timestamp"}
        )

    if pollutant not in chart_data.columns:
        st.warning(f"{pollutant_name(pollutant)} data is unavailable.")
        return

    chart_data = chart_data.dropna(
        subset=["timestamp", pollutant]
    )

    if chart_data.empty:
        st.info("No valid measurements are available for this chart.")
        return

    chart = px.line(
        chart_data,
        x="timestamp",
        y=pollutant,
        markers=True,
        title=title,
        labels={
            "timestamp": x_title,
            pollutant: pollutant_unit(pollutant),
        },
        color_discrete_sequence=[
            POLLUTANT_COLORS.get(pollutant, "#2563eb")
        ],
    )

    chart.update_traces(
        hovertemplate=(
            "%{x}<br>"
            + pollutant_unit(pollutant)
            + ": %{y:.2f}"
            + "<extra></extra>"
        ),
        line=dict(width=3),
    )

    chart.update_layout(
        template="plotly_white",
        hovermode="x unified",
        margin=dict(l=20, r=20, t=65, b=20),
        title=dict(x=0.02),
        yaxis=dict(
            title=pollutant_unit(pollutant),
            rangemode="tozero",
        ),
        xaxis=dict(title=x_title),
    )

    st.plotly_chart(chart, use_container_width=True)
    st.caption(explanation)


def show_scatter_chart(frame, pollutant):
    """Compare pollutant concentration with environmental conditions."""

    required = ["temperature", "humidity", pollutant]

    if not all(column in frame.columns for column in required):
        st.info("Temperature or humidity measurements are unavailable.")
        return

    points = frame.dropna(subset=required)

    if points.empty:
        st.info("Not enough complete environmental measurements.")
        return

    chart = px.scatter(
        points,
        x="temperature",
        y=pollutant,
        color="humidity",
        hover_name="station" if "station" in points.columns else None,
        title=f"{pollutant_name(pollutant)} vs Temperature and Humidity",
        labels={
            "temperature": "Temperature (°C)",
            pollutant: pollutant_unit(pollutant),
            "humidity": "Humidity (%)",
        },
        color_continuous_scale="Viridis",
    )

    chart.update_layout(
        template="plotly_white",
        margin=dict(l=20, r=20, t=65, b=20),
        coloraxis_colorbar_title="Humidity (%)",
    )

    st.plotly_chart(chart, use_container_width=True)

    st.caption(
        "Each dot represents an observation. Colour represents humidity. "
        "This chart shows relationships, not proof of causation."
    )


def show_station_metrics(frame, pollutant):
    """Display useful summary metrics."""

    if frame.empty or pollutant not in frame.columns:
        st.info("No measurements available for the selected pollutant.")
        return

    values = frame[pollutant].dropna()

    if values.empty:
        st.info("No valid measurements available.")
        return

    a, b, c, d = st.columns(4)

    a.metric("Average", f"{values.mean():.1f} µg/m³")
    b.metric("Maximum", f"{values.max():.1f} µg/m³")
    c.metric("Minimum", f"{values.min():.1f} µg/m³")
    d.metric("Observations", f"{len(values):,}")


def aggregate_readings(frame, pollutant, resolution):
    """Aggregate readings for a readable time-series chart."""

    if frame.empty or "timestamp" not in frame.columns:
        return pd.DataFrame()

    if pollutant not in frame.columns:
        return pd.DataFrame()

    data = frame.dropna(subset=["timestamp", pollutant]).copy()

    if data.empty:
        return pd.DataFrame()

    data = data.set_index("timestamp")

    if resolution == "15-minute":
        rule = "15min"
    elif resolution == "Hourly":
        rule = "h"
    else:
        rule = "D"

    result = (
        data[pollutant]
        .resample(rule)
        .mean()
        .dropna()
        .to_frame(pollutant)
    )

    return result


# ============================================================
# OVERVIEW DASHBOARD
# ============================================================

if page == "Overview Dashboard":

    st.subheader("Historical Air Quality")

    if hist.empty:
        st.info(
            "No historical observations have been uploaded yet. "
            "Go to Historical Data to import a CSV file."
        )

    else:
        historical = prepare_data(hist)

        a, b, c, d = st.columns(4)

        a.metric(
            "Monitoring Stations",
            historical["station"].nunique()
            if "station" in historical.columns else 0,
        )

        b.metric("Total Observations", f"{len(historical):,}")

        if "pm25" in historical.columns:
            c.metric(
                "Average PM2.5",
                f"{historical.pm25.mean():.1f} µg/m³",
            )

            d.metric(
                "High PM2.5 Observations",
                int((historical.pm25 >= 60).sum()),
            )
        else:
            c.metric("Average PM2.5", "—")
            d.metric("High PM2.5 Observations", "—")

        st.divider()

        if "pm25" in historical.columns:
            trend = daily_trend(historical)

            show_trend_chart(
                trend,
                "pm25",
                "Daily Average PM2.5",
                "Each point represents the average PM2.5 concentration "
                "recorded during one day. Historical observations only.",
            )

    st.divider()

    st.subheader("Virtual IoT Sensor Network")

    st.warning(
        "SIMULATED DATA — These readings are generated by software. "
        "They do not come from physical IoT devices."
    )

    if sim.empty:
        st.info("No simulated readings have been generated yet.")

    else:
        simulated = prepare_data(sim)

        a, b, c = st.columns(3)

        a.metric(
            "Virtual Stations",
            simulated.station.nunique()
            if "station" in simulated.columns else 0,
        )

        c.metric("Simulated Readings", f"{len(simulated):,}")

        if "pm25" in simulated.columns:
            latest = simulated.sort_values("timestamp").iloc[-1]
            b.metric(
                "Latest PM2.5",
                f"{latest.pm25:.1f} µg/m³",
            )
        else:
            b.metric("Latest PM2.5", "—")

        st.subheader("Latest Virtual Sensor Readings")
        show_frame(simulated.tail(10))


# ============================================================
# HISTORICAL DATA
# ============================================================

elif page == "Historical Data":

    st.subheader("Import Historical Air Quality Data")

    st.write(
        "Upload a CSV dataset containing historical air-quality "
        "measurements. Map your source columns to the standard fields."
    )

    upload = st.file_uploader(
        "Choose CSV file",
        type=["csv"],
        help="Required fields: timestamp, station and PM2.5.",
    )

    if upload is not None:

        try:
            raw = pd.read_csv(upload)

            if raw.empty:
                st.error("The uploaded CSV file is empty.")

            else:
                st.subheader("Column Mapping")

                st.caption(
                    "Select which CSV column corresponds to each field. "
                    "Choose Not Available for fields missing from your file."
                )

                options = ["(not available)"] + list(raw.columns)

                fields = [
                    "timestamp",
                    "station",
                    "pm25",
                    "pm10",
                    "latitude",
                    "longitude",
                    "temperature",
                    "humidity",
                ]

                mapping = {}
                cols = st.columns(4)

                for index, field in enumerate(fields):

                    default_index = (
                        options.index(field)
                        if field in options else 0
                    )

                    mapping[field] = cols[index % 4].selectbox(
                        field,
                        options,
                        index=default_index,
                        key=f"mapping_{field}",
                    )

                if st.button(
                    "Validate and Import Data",
                    type="primary",
                ):

                    try:
                        clean, issues = normalize_csv(raw, mapping)

                        st.subheader("Validation Results")
                        st.write(issues)

                        if clean.empty:
                            st.error(
                                "No valid observations were found. "
                                "Check your column mapping and CSV values."
                            )

                        else:
                            result = save_uploaded_historical(
                                clean,
                                upload.name,
                            )

                            st.success(
                                f"Imported {result['records']} new "
                                "observations. Duplicate rows were skipped."
                            )

                            st.dataframe(
                                clean.head(50),
                                use_container_width=True,
                                hide_index=True,
                            )

                            refresh_data()

                    except Exception as error:
                        st.error(f"Import failed: {error}")

        except Exception as error:
            st.error(f"Could not read the CSV file: {error}")

    st.divider()

    st.subheader("Stored Historical Observations")
    show_frame(hist, "No historical observations have been imported.")

    if not hist.empty:
        st.download_button(
            "Download Historical CSV",
            report_csv(hist),
            file_name="aeropulse_historical_data.csv",
            mime="text/csv",
        )

    st.divider()

    st.subheader("Manage Uploaded Files")

    batches = list_upload_batches()

    if batches.empty:
        st.info("No tracked uploaded files are available.")

    else:
        display = batches.copy()

        display["Imported records"] = display.record_count

        display["Imported at"] = (
            pd.to_datetime(
                display.imported_at,
                utc=True,
                errors="coerce",
            )
            .dt.strftime("%Y-%m-%d %H:%M UTC")
        )

        st.dataframe(
            display[
                ["filename", "Imported records", "Imported at"]
            ].rename(
                columns={"filename": "Uploaded File"}
            ),
            use_container_width=True,
            hide_index=True,
        )

        labels = {
            (
                f"{row.filename} · {row.record_count} records · "
                f"{row.upload_id[:8]}"
            ): row.upload_id
            for row in batches.itertuples(index=False)
        }

        selected = st.selectbox(
            "Select an uploaded file to remove",
            list(labels.keys()),
        )

        selected_id = labels[selected]

        selected_batch = batches[
            batches.upload_id == selected_id
        ].iloc[0]

        st.warning(
            f"Removing this upload will delete "
            f"{int(selected_batch.record_count)} associated records."
        )

        confirm_one = st.checkbox(
            "I understand that this upload and its associated records "
            "will be permanently deleted."
        )

        if st.button(
            "Remove Selected Upload",
            disabled=not confirm_one,
        ):

            try:
                removed = remove_upload_batch(selected_id)

                st.success(
                    f"Removed {removed['files']} file and "
                    f"{removed['records']} records."
                )

                refresh_data()

            except Exception as error:
                st.error(f"Could not remove upload: {error}")

        st.divider()

        total_records = int(batches.record_count.sum())

        st.warning(
            f"Delete all {len(batches)} uploaded files and "
            f"{total_records} associated historical records."
        )

        confirm_all = st.checkbox(
            "I understand that all uploaded files and their records "
            "will be permanently deleted."
        )

        if st.button(
            "Delete All Uploaded Files",
            type="secondary",
            disabled=not confirm_all,
        ):

            try:
                removed = remove_all_upload_batches()

                st.success(
                    f"Removed {removed['files']} files and "
                    f"{removed['records']} records."
                )

                refresh_data()

            except Exception as error:
                st.error(f"Could not delete uploads: {error}")


# ============================================================
# SIMULATED IOT MONITORING
# ============================================================

elif page == "Simulated IoT Monitoring":

    st.subheader("Virtual IoT Sensor Control Center")

    st.warning(
        "SIMULATED IoT DATA — No physical sensors are connected."
    )

    st.write(
        "Generate virtual sensor readings for the software-only "
        "air-quality monitoring environment."
    )

    st.caption(
        "The simulation controls below manage the session state. "
        "Readings are stored only when you select Generate and Store."
    )

    n = st.slider(
        "Number of readings to generate",
        min_value=24,
        max_value=720,
        value=288,
        step=24,
        help="288 readings represent 72 hours of 15-minute aggregate sampling.",
    )

    seed = st.number_input(
        "Random seed",
        min_value=0,
        max_value=999999,
        value=42,
        step=1,
    )

    if "sim_running" not in st.session_state:
        st.session_state.sim_running = False

    a, b, c = st.columns(3)

    if a.button("▶ Start Simulation"):
        st.session_state.sim_running = True

    if b.button("⏸ Pause / Resume"):
        st.session_state.sim_running = not st.session_state.sim_running

    if c.button("⏹ Stop Simulation"):
        st.session_state.sim_running = False

    if st.session_state.sim_running:
        st.success("Simulation session: Running")
    else:
        st.info("Simulation session: Stopped")

    st.divider()

    if st.button(
        "Generate and Store Readings",
        type="primary",
    ):

        try:
            batch = generate_readings(
                count=int(n),
                seed=int(seed),
            )

            save_simulated(batch)

            st.success(
                f"Successfully stored {len(batch)} simulated readings."
            )

            refresh_data()

        except Exception as error:
            st.error(f"Simulation failed: {error}")

    st.divider()

    st.subheader("Virtual Sensor Network")

    if sim.empty:
        st.info("Generate readings to populate the virtual sensor network.")

    else:
        simulated = prepare_data(sim)

        a, b, c = st.columns(3)

        a.metric(
            "Virtual Stations",
            simulated.station.nunique()
            if "station" in simulated.columns else 0,
        )

        b.metric("Total Readings", f"{len(simulated):,}")

        if "pm25" in simulated.columns:
            c.metric(
                "Average PM2.5",
                f"{simulated.pm25.mean():.1f} µg/m³",
            )

        st.subheader("Latest Sensor Records")
        show_frame(simulated.tail(100))


# ============================================================
# SIMULATION TRENDS AND MAP
# ============================================================

elif page == "Simulation Trends & Map":

    st.subheader("Virtual Sensor Analytics")

    st.warning(
        "SIMULATION ENVIRONMENT — All readings and virtual station "
        "coordinates shown here are software-generated."
    )

    if sim.empty:
        st.info(
            "No simulated readings are available. "
            "Open Simulated IoT Monitoring and generate readings first."
        )

    else:
        simulated = prepare_data(sim)

        if "station" not in simulated.columns:
            st.error("The simulated dataset does not contain a station column.")

        else:
            stations = sorted(
                simulated.station.dropna().unique().tolist()
            )

            station_choice = st.selectbox(
                "Select Virtual Station",
                ["All Stations"] + stations,
            )

            view = (
                simulated
                if station_choice == "All Stations"
                else simulated[
                    simulated.station == station_choice
                ]
            )

            pollutants = available_pollutants(view)

            if not pollutants:
                st.warning("No valid pollutant measurements are available.")

            else:
                pollutant = st.selectbox(
                    "Select Pollutant",
                    pollutants,
                    format_func=pollutant_name,
                )

                st.divider()

                st.subheader("Sensor Summary")
                show_station_metrics(view, pollutant)

                st.divider()

                st.subheader("Pollution Trend")

                resolution = st.selectbox(
                    "Chart time resolution",
                    ["15-minute", "Hourly", "Daily"],
                    index=1,
                )

                trend = aggregate_readings(
                    view,
                    pollutant,
                    resolution,
                )

                show_trend_chart(
                    trend,
                    pollutant,
                    (
                        f"{pollutant_name(pollutant)} — "
                        f"{station_choice} ({resolution} Average)"
                    ),
                    (
                        f"Each point represents the average "
                        f"{pollutant_name(pollutant)} concentration "
                        f"for the selected time interval. "
                        "These are simulated readings, not physical measurements."
                    ),
                    x_title="Time",
                )

                st.divider()

                st.subheader("Virtual Station Locations")

                if not {
                    "latitude",
                    "longitude",
                }.issubset(simulated.columns):

                    st.info(
                        "The simulated dataset does not contain "
                        "latitude and longitude columns."
                    )

                else:
                    locations = simulated.dropna(
                        subset=["latitude", "longitude"]
                    ).copy()

                    if locations.empty:
                        st.info("No virtual station coordinates are available.")

                    else:
                        latest = (
                            locations
                            .sort_values("timestamp")
                            .groupby("station")
                            .tail(1)
                        )

                        if pollutant in latest.columns:
                            map_chart = px.scatter_mapbox(
                                latest,
                                lat="latitude",
                                lon="longitude",
                                color=pollutant,
                                size=pollutant,
                                hover_name="station",
                                hover_data={
                                    "latitude": ":.4f",
                                    "longitude": ":.4f",
                                    pollutant: ":.1f",
                                    "timestamp": True,
                                },
                                color_continuous_scale="RdYlGn_r",
                                size_max=22,
                                zoom=10,
                                title="Latest Simulated Pollution by Station",
                                labels={
                                    pollutant: pollutant_unit(pollutant)
                                },
                            )

                            map_chart.update_layout(
                                mapbox_style="open-street-map",
                                template="plotly_white",
                                margin=dict(l=0, r=0, t=60, b=0),
                            )

                            st.plotly_chart(
                                map_chart,
                                use_container_width=True,
                            )

                            st.caption(
                                "Each marker represents a virtual station. "
                                "Marker colour and size represent its latest "
                                "simulated pollutant reading."
                            )

                        else:
                            st.info("The selected pollutant is unavailable on the map.")

                        st.subheader("Latest Reading by Virtual Station")

                        columns = [
                            column
                            for column in [
                                "station",
                                "timestamp",
                                "pm25",
                                "pm10",
                                "temperature",
                                "humidity",
                                "latitude",
                                "longitude",
                            ]
                            if column in latest.columns
                        ]

                        show_frame(
                            latest[columns].sort_values("station")
                        )


# ============================================================
# POLLUTION HOTSPOTS
# ============================================================

elif page == "Pollution Hotspots":

    st.subheader("Historical Pollution Hotspot Analysis")

    st.caption(
        "This analysis ranks monitoring stations using historical "
        "PM2.5 measurements. It does not use simulated readings."
    )

    threshold = st.number_input(
        "High PM2.5 threshold (µg/m³)",
        min_value=0.0,
        max_value=1000.0,
        value=60.0,
    )

    hotspots = rank_hotspots(hist, threshold)

    show_frame(
        hotspots,
        "Upload historical observations to calculate pollution hotspots.",
    )

    if (
        not hotspots.empty
        and {"latitude", "longitude"}.issubset(hotspots.columns)
    ):

        mapped = hotspots.dropna(
            subset=["latitude", "longitude"]
        )

        if not mapped.empty:

            st.subheader("Historical Monitoring Station Locations")

            st.map(
                mapped.rename(
                    columns={
                        "latitude": "lat",
                        "longitude": "lon",
                    }
                )[["lat", "lon"]]
            )

            st.caption(
                "Locations are taken from uploaded historical coordinates. "
                "The ranking is based on recorded PM2.5 measurements."
            )


# ============================================================
# HISTORICAL TREND ANALYSIS
# ============================================================

elif page == "Trend Analysis":

    st.subheader("Historical Pollution Trend Analysis")

    if hist.empty:
        st.info("Upload historical observations to explore trends.")

    else:
        historical = prepare_data(hist)

        stations = (
            sorted(historical.station.dropna().unique().tolist())
            if "station" in historical.columns
            else []
        )

        station = st.selectbox(
            "Monitoring Station",
            ["All Stations"] + stations,
        )

        view = (
            historical
            if station == "All Stations"
            else historical[historical.station == station]
        )

        pollutants = available_pollutants(view)

        if not pollutants:
            st.warning("No pollutant measurements are available.")

        else:
            pollutant = st.selectbox(
                "Pollutant",
                pollutants,
                format_func=pollutant_name,
            )

            st.divider()

            st.subheader("Historical Measurement Summary")
            show_station_metrics(view, pollutant)

            st.divider()

            daily = daily_trend(view, pollutant)

            show_trend_chart(
                daily,
                pollutant,
                f"Daily Average {pollutant_name(pollutant)} — {station}",
                (
                    "Each point represents the average daily concentration "
                    "calculated from uploaded historical observations. "
                    "An increasing line indicates increasing measured values."
                ),
            )

            st.divider()

            st.subheader("Monthly Pollution Comparison")

            monthly = (
                view.set_index("timestamp")[pollutant]
                .resample("MS")
                .mean()
                .dropna()
                .to_frame(pollutant)
            )

            show_trend_chart(
                monthly,
                pollutant,
                f"Monthly Average {pollutant_name(pollutant)} — {station}",
                (
                    "Each point represents the average concentration "
                    "for one calendar month."
                ),
                x_title="Month",
            )

            st.divider()

            st.subheader("Environmental Condition Comparison")

            show_scatter_chart(view, pollutant)


# ============================================================
# AI PREDICTIONS
# ============================================================

elif page == "AI Predictions":

    st.subheader("Machine Learning — Next-Day PM2.5 Estimate")

    st.caption(
        "Models are trained only on historical uploaded observations. "
        "Simulated readings are not used for model training."
    )

    if hist.empty:
        st.info(
            "Upload historical observations before training a prediction model."
        )

    else:
        historical = prepare_data(hist)

        stations = sorted(
            historical.station.dropna().unique().tolist()
        )

        if not stations:
            st.warning("No monitoring stations are available.")
        else:
            station = st.selectbox(
                "Select Monitoring Station",
                stations,
            )

            threshold = st.number_input(
                "High PM2.5 classification threshold (µg/m³)",
                min_value=0.0,
                max_value=1000.0,
                value=60.0,
            )

            st.divider()

            if st.button(
                "Train Model and Predict",
                type="primary",
            ):

                try:
                    result = train_and_predict(
                        historical[
                            historical.station == station
                        ],
                        threshold,
                    )

                    if result:

                        a, b = st.columns(2)

                        a.metric(
                            "Next-Day PM2.5 Estimate",
                            f"{result['prediction']:.1f} µg/m³",
                        )

                        probability = result.get("probability")

                        b.metric(
                            "High PM2.5 Probability",
                            (
                                f"{probability:.1%}"
                                if probability is not None
                                else "Unavailable"
                            ),
                        )

                        st.divider()

                        st.subheader("Model Information")
                        st.write("Regression Model:", result["regressor"])

                        st.subheader("Evaluation Metrics")
                        st.write(result["metrics"])

                    else:
                        st.warning(
                            "Not enough consecutive historical observations "
                            "to train and validate the model. "
                            "Upload a longer station history."
                        )

                except Exception as error:
                    st.error(
                        f"Model training could not be completed: {error}"
                    )


# ============================================================
# HISTORICAL POLLUTION MAP
# ============================================================

elif page == "Pollution Map":

    st.subheader("Historical Air Quality Monitoring Map")

    st.caption(
        "This map displays only locations supplied in historical datasets."
    )

    if hist.empty:
        st.info("Upload historical data to display monitoring locations.")

    elif not {
        "latitude",
        "longitude",
    }.issubset(hist.columns):

        st.info("The historical dataset does not contain location columns.")

    else:
        historical = prepare_data(hist)

        geo = historical.dropna(
            subset=["latitude", "longitude"]
        )

        if geo.empty:
            st.info("No valid historical coordinates are available.")

        else:
            latest = (
                geo.sort_values("timestamp")
                .groupby("station")
                .tail(1)
            )

            st.subheader("Latest Reading by Historical Station")

            st.map(
                latest.rename(
                    columns={
                        "latitude": "lat",
                        "longitude": "lon",
                    }
                )[["lat", "lon"]]
            )

            columns = [
                column
                for column in [
                    "station",
                    "timestamp",
                    "pm25",
                    "pm10",
                ]
                if column in latest.columns
            ]

            show_frame(latest[columns])

    st.warning(
        "Historical locations only. Virtual IoT stations are displayed "
        "separately in Simulation Trends & Map."
    )


# ============================================================
# ALERTS
# ============================================================

elif page == "Alerts":

    st.subheader("Air Quality Alert Analysis")

    threshold = st.number_input(
        "PM2.5 alert threshold (µg/m³)",
        min_value=0.0,
        max_value=1000.0,
        value=60.0,
    )

    historical_alerts = make_alerts(
        hist,
        threshold,
        "Historical observation",
    )

    simulated_alerts = make_alerts(
        sim,
        threshold,
        "Simulated sensor",
    )

    alerts = pd.concat(
        [historical_alerts, simulated_alerts],
        ignore_index=True,
    )

    if alerts.empty:
        st.success("No alerts are available for the current data and threshold.")
    else:
        show_frame(alerts)

    st.caption(
        "Alerts are analytical indicators. They are not official warnings "
        "or emergency notifications."
    )


# ============================================================
# REPORTS
# ============================================================

elif page == "Reports":

    st.subheader("Download AEROPULSE AI Reports")

    source = st.radio(
        "Select Report Dataset",
        [
            "Historical Observations",
            "Simulated Readings",
        ],
        horizontal=True,
    )

    selected_data = (
        hist
        if source == "Historical Observations"
        else sim
    )

    if selected_data.empty:
        st.info("No records are available for this report.")

    else:
        st.metric(
            "Records Available",
            f"{len(selected_data):,}",
        )

        st.dataframe(
            selected_data.head(20),
            use_container_width=True,
            hide_index=True,
        )

        filename = (
            "aeropulse_historical_report.csv"
            if source == "Historical Observations"
            else "aeropulse_simulated_report.csv"
        )

        st.download_button(
            "Download CSV Report",
            report_csv(selected_data),
            file_name=filename,
            mime="text/csv",
            type="primary",
        )

    st.caption(
        "Historical and simulated readings are exported separately. "
        "Predictions are not silently mixed into observation reports."
    )


# ============================================================
# MODEL PERFORMANCE
# ============================================================

elif page == "Model Performance":

    st.subheader("Machine Learning Model Evaluation")

    st.info(
        "Model evaluation is performed using historical observations only."
    )

    st.write(
        """
        **How to view model performance:**

        1. Upload a historical air-quality dataset.
        2. Open AI Predictions.
        3. Select a monitoring station.
        4. Train the model.
        5. Review the available evaluation metrics.
        """
    )

    st.warning(
        "No fabricated accuracy score or pre-trained performance "
        "result is displayed. Evaluation depends on the uploaded data."
    )


# ============================================================
# ABOUT PROJECT
# ============================================================

elif page == "About Project":

    st.subheader("About AEROPULSE AI")

    st.write(
        """
        AEROPULSE AI is a software-based environmental intelligence
        platform designed to demonstrate air-quality monitoring,
        virtual IoT sensing, pollution analysis and machine learning.
        """
    )

    st.divider()

    st.subheader("System Modules")

    modules = [
        (
            "Historical Data Management",
            "Imports, validates and stores user-provided air-quality datasets.",
        ),
        (
            "Virtual IoT Simulation",
            "Generates software-based sensor readings with virtual stations.",
        ),
        (
            "Pollution Hotspot Detection",
            "Ranks historical monitoring stations using PM2.5 measurements.",
        ),
        (
            "Trend Analysis",
            "Explores daily and monthly pollutant concentration patterns.",
        ),
        (
            "AI Prediction",
            "Uses historical station data to estimate next-day PM2.5.",
        ),
        (
            "Alert System",
            "Identifies readings that cross a configurable PM2.5 threshold.",
        ),
        (
            "Geographical Visualization",
            "Displays historical and virtual station locations separately.",
        ),
    ]

    for title, description in modules:
        with st.expander(title):
            st.write(description)

    st.divider()

    st.subheader("Data Architecture")

    st.markdown(
        """
        - **Historical Data:** User-uploaded observations.
        - **Simulated Data:** Software-generated virtual sensor readings.
        - **Predicted Data:** Machine-learning estimates based on historical data.
        """
    )

    st.subheader("Project Limitations")

    st.markdown(
        """
        - Virtual sensor readings are not physical measurements.
        - Prediction quality depends on historical data quantity and quality.
        - Map accuracy depends on the supplied station coordinates.
        - Correlation charts do not establish causation.
        - Results depend on consistent timestamps and pollutant units.
        """
    )

    st.success(
        "AEROPULSE AI demonstrates an end-to-end software-based "
        "environmental monitoring workflow without requiring physical IoT hardware."
    )

# ============================================================
# LIVE OPENAQ DATA — REAL OBSERVATIONS
# ============================================================

elif page == "Live OpenAQ Data":

    st.subheader("Live Air Quality — OpenAQ Stations")

    st.caption(
        "Actual station observations retrieved from OpenAQ API v3. "
        "These are not simulated readings or city-wide AQI values."
    )

    st.info(
        "The latest value available from a station may not be a "
        "measurement taken at this exact moment. Check each timestamp."
    )

    left, right, third = st.columns(3)

    latitude = left.number_input(
        "Search latitude",
        min_value=-90.0,
        max_value=90.0,
        value=13.0827,
        format="%.4f",
    )

    longitude = right.number_input(
        "Search longitude",
        min_value=-180.0,
        max_value=180.0,
        value=80.2707,
        format="%.4f",
    )

    radius_km = third.selectbox(
        "Search radius",
        [5, 10, 20, 30, 50],
        index=2,
        format_func=lambda value: f"{value} km",
    )

    max_stations = st.slider(
        "Maximum stations to query",
        min_value=5,
        max_value=20,
        value=10,
    )

    if st.button("Fetch Real Station Readings", type="primary"):

        try:
            with st.spinner("Connecting to OpenAQ and retrieving station data..."):
                observations, stations = fetch_nearby_observations(
                    latitude=latitude,
                    longitude=longitude,
                    radius_m=radius_km * 1000,
                    max_locations=max_stations,
                )

                inserted = save_openaq_observations(observations)

            st.session_state["openaq_last_fetch"] = {
                "stations": len(stations),
                "observations": len(observations),
                "inserted": inserted,
            }

            if observations.empty:
                st.warning(
                    "No PM2.5 or PM10 observations were returned for "
                    "these stations. Try a larger radius or another area."
                )
            else:
                st.success(
                    f"Retrieved {len(observations)} observations. "
                    f"Saved {inserted} new records; duplicates were skipped."
                )

        except OpenAQError as error:
            st.error(str(error))

        except Exception as error:
            st.error(f"Data retrieval failed: {error}")

    data = load_openaq_observations()

    if data.empty:
        st.info(
            "No OpenAQ readings are stored yet. Select an area and "
            "press Fetch Real Station Readings."
        )

    else:
        latest = (
            data.sort_values("timestamp")
            .groupby(["station", "pollutant"], as_index=False)
            .tail(1)
        )

        a, b, c = st.columns(3)

        a.metric("Stations with readings", latest["station"].nunique())
        b.metric("Stored observations", f"{len(data):,}")

        newest = data["timestamp"].max()
        c.metric(
            "Newest observation (UTC)",
            newest.strftime("%Y-%m-%d %H:%M") if pd.notna(newest) else "—",
        )

        st.divider()
        st.subheader("Latest Reading by Station")

        pollutant = st.selectbox(
            "Choose pollutant",
            sorted(latest["pollutant"].dropna().unique()),
            format_func=lambda value: value.upper(),
        )

        selected = latest[latest["pollutant"] == pollutant].copy()

        # Never compare values expressed in different units.
        units = selected["unit"].dropna().unique().tolist()

        if len(units) > 1:
            st.warning(
                "The selected pollutant has multiple measurement units. "
                "Choose a consistent unit before comparing stations."
            )
            unit = st.selectbox("Measurement unit", units)
            selected = selected[selected["unit"] == unit]
        elif units:
            unit = units[0]
        else:
            unit = "unit not reported"

        if not selected.empty:
            chart = px.bar(
                selected.sort_values("value", ascending=False),
                x="station",
                y="value",
                color="value",
                title=f"Latest {pollutant.upper()} Reading by Station",
                labels={
                    "station": "Monitoring station",
                    "value": f"Concentration ({unit})",
                },
                hover_data=["timestamp", "city", "sensor_id"],
                color_continuous_scale="OrRd",
            )

            chart.update_layout(
                template="plotly_white",
                xaxis_title="Monitoring station",
                yaxis_title=f"Concentration ({unit})",
                margin=dict(l=20, r=20, t=65, b=80),
            )

            st.plotly_chart(chart, use_container_width=True)

            st.caption(
                "Each bar is the latest available observation for that "
                "station and pollutant. Different timestamps mean the "
                "readings are not necessarily simultaneous."
            )

        st.divider()
        st.subheader("Station Observation Details")

        columns = [
            "station", "city", "pollutant", "value", "unit",
            "timestamp", "latitude", "longitude", "source",
        ]

        st.dataframe(
            data[columns].head(200),
            use_container_width=True,
            hide_index=True,
        )

        st.download_button(
            "Download OpenAQ Observations",
            data.to_csv(index=False).encode("utf-8"),
            file_name="aeropulse_openaq_observations.csv",
            mime="text/csv",
        )
