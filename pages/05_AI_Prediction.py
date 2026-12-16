
"""AEROPULSE AI — Phase 4B and 4E
"""

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from modules.visualization import render_plotly_chart
from modules.table_style import display_dataframe
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error

from modules.openaq_preparation import (
    load_raw_openaq,
    prepare_openaq_observations,
)

from modules.forecasting import forecast_station

from modules.model_evaluation import (
    calculate_metrics,
    build_prediction_comparison,
    compare_models,
    get_best_model,
)


st.set_page_config(
    page_title="AI Prediction | AEROPULSE AI",
    page_icon="🤖",
    layout="wide",
)

st.title("🤖 AEROPULSE AI — Pollution Forecasting")

st.caption(
    "Phase 4B: Experimental forecasting | "
    "Phase 4E: Model evaluation"
)

st.warning(
    "Experimental research predictions only. "
    "These results are not official air-quality forecasts "
    "or public-health advice."
)

st.info(
    "Only real OpenAQ observations are used. "
    "Virtual IoT readings, manually uploaded CSV data, "
    "and previously generated predictions are excluded."
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

FEATURES = [
    "lag_0",
    "lag_1",
    "lag_2",
    "lag_3",
    "rolling_mean_3",
    "rolling_mean_6",
    "hour_sin",
    "hour_cos",
]


# --------------------------------------------------
# HOURLY DATA PREPARATION
# --------------------------------------------------

def make_hourly_series(group):

    data = group.copy()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        utc=True,
        errors="coerce",
    )

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce",
    )

    data = data.dropna(
        subset=["timestamp", "value"]
    )

    if data.empty:
        return pd.Series(dtype=float)

    hourly = (
        data.set_index("timestamp")["value"]
        .resample("h")
        .mean()
    )

    index = pd.date_range(
        start=hourly.index.min().floor("h"),
        end=hourly.index.max().floor("h"),
        freq="h",
        tz="UTC",
    )

    return hourly.reindex(index)


# --------------------------------------------------
# FEATURE ENGINEERING
# --------------------------------------------------

def make_features(hourly):

    frame = pd.DataFrame(index=hourly.index)

    for lag in range(4):
        frame[f"lag_{lag}"] = hourly.shift(lag)

    frame["rolling_mean_3"] = (
        hourly.rolling(3, min_periods=3).mean()
    )

    frame["rolling_mean_6"] = (
        hourly.rolling(6, min_periods=6).mean()
    )

    frame["hour_sin"] = np.sin(
        2 * np.pi * frame.index.hour / 24
    )

    frame["hour_cos"] = np.cos(
        2 * np.pi * frame.index.hour / 24
    )

    frame["target"] = hourly.shift(-1)

    return frame


# --------------------------------------------------
# MODEL EXPERIMENT
# --------------------------------------------------

def run_experiment(data, pollutant, unit):

    selected = data[
        (data["pollutant"] == pollutant)
        & (data["unit"] == unit)
    ].copy()

    if selected.empty:
        raise ValueError(
            "No observations available for this selection."
        )

    train_parts = []
    test_parts = []
    forecast_rows = []

    eligible_sensors = 0

    for sensor_id, group in selected.groupby("sensor_id"):

        hourly = make_hourly_series(group)

        if hourly.notna().sum() < 72:
            continue

        features = make_features(hourly)

        supervised = features.dropna(
            subset=FEATURES + ["target"]
        )

        if len(supervised) < 48:
            continue

        split = int(len(supervised) * 0.8)

        if split < 24 or len(supervised) - split < 8:
            continue

        train_parts.append(
            supervised.iloc[:split]
        )

        test_parts.append(
            supervised.iloc[split:]
        )

        eligible_sensors += 1

        latest_time = hourly.last_valid_index()

        if latest_time is not None:

            latest_features = features.loc[
                [latest_time], FEATURES
            ]

            if not latest_features.isna().any(axis=None):

                forecast_rows.append({
                    "sensor_id": sensor_id,
                    "last_observation_hour": latest_time,
                    "features": latest_features,
                })

    if not train_parts or not test_parts:

        raise ValueError(
            "Insufficient hourly history. "
            "At least 72 observed hourly values and "
            "enough consecutive samples are required."
        )

    train = pd.concat(train_parts).sort_index()
    test = pd.concat(test_parts).sort_index()

    X_train = train[FEATURES]
    y_train = train["target"]

    X_test = test[FEATURES]
    y_test = test["target"]

    # Models
    models = {
        "Linear Regression": LinearRegression(),

        "Random Forest": RandomForestRegressor(
            n_estimators=200,
            max_depth=8,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=-1,
        ),
    }

    model_results = {}
    predictions = {}

    # Train and evaluate
    for name, model in models.items():

        model.fit(X_train, y_train)

        predicted = model.predict(X_test)

        metrics = calculate_metrics(
            y_test.to_numpy(),
            predicted,
        )

        model_results[name] = metrics

        predictions[name] = predicted

    # Persistence baseline
    baseline = X_test["lag_0"].to_numpy()

    model_results["Persistence Baseline"] = (
        calculate_metrics(
            y_test.to_numpy(),
            baseline,
        )
    )

    predictions["Persistence Baseline"] = baseline

    # Build evaluation table
    comparison_metrics = compare_models(
        model_results
    )

    if comparison_metrics.empty:
        raise ValueError(
            "Model evaluation did not produce valid metrics."
        )

    best_model = get_best_model(
        comparison_metrics
    )

    # Actual vs predicted
    comparison = pd.DataFrame({
        "Actual": y_test.to_numpy(),
        **predictions,
    })

    comparison["Test Sample"] = np.arange(
        1, len(comparison) + 1
    )

    # Train final models using all available history
    all_data = pd.concat(
        [train, test]
    ).sort_index()

    forecasts = []

    for name, model in models.items():

        model.fit(
            all_data[FEATURES],
            all_data["target"],
        )

        for item in forecast_rows:

            estimate = float(
                model.predict(
                    item["features"]
                )[0]
            )

            forecasts.append({
                "Sensor ID": item["sensor_id"],
                "Model": name,
                "Last Observation": (
                    item["last_observation_hour"]
                ),
                "Forecast Hour": (
                    item["last_observation_hour"]
                    + pd.Timedelta(hours=1)
                ),
                "Predicted Value": max(0.0, estimate),
            })

    return {
        "metrics": comparison_metrics,
        "best_model": best_model,
        "comparison": comparison,
        "forecasts": pd.DataFrame(forecasts),
        "eligible_sensors": eligible_sensors,
        "training_rows": len(train),
        "testing_rows": len(test),
    }


# --------------------------------------------------
# LOAD REAL OPENAQ DATA
# --------------------------------------------------

try:

    with st.spinner(
        "Loading real OpenAQ observations..."
    ):

        raw = load_raw_openaq()

        prepared = prepare_openaq_observations(
            raw
        )

except Exception as exc:

    st.error(
        f"Could not load OpenAQ observations: {exc}"
    )

    st.stop()


if prepared.empty:

    st.warning(
        "No usable OpenAQ observations available."
    )

    st.stop()


required_columns = {
    "timestamp",
    "value",
    "pollutant",
    "unit",
    "sensor_id",
}

missing_columns = (
    required_columns - set(prepared.columns)
)

if missing_columns:

    st.error(
        "Missing required columns: "
        + ", ".join(sorted(missing_columns))
    )

    st.stop()



# --------------------------------------------------
# PHASE 8B — MULTI-DAY DAILY FORECASTING
# --------------------------------------------------

st.divider()
st.header("Phase 8B — Multi-day PM2.5 Forecast")

st.caption(
    "Daily station-level estimates with chronological holdout evaluation "
    "and empirical error ranges."
)

st.info(
    "This model uses real OpenAQ PM2.5 observations only. Forecasts are "
    "experimental estimates, not official air-quality forecasts. Weather "
    "covariates are not currently available as aligned future weather forecasts "
    "in this workflow, so they are not used."
)

pm25_data = prepared[
    prepared["pollutant"].eq("pm25")
].copy()

if pm25_data.empty:
    st.warning(
        "No PM2.5 observations are available for multi-day forecasting."
    )

else:
    forecast_horizon = st.slider(
        "Forecast horizon (days)",
        min_value=1,
        max_value=14,
        value=7,
        key="phase8b_horizon",
    )

    sensor_options = sorted(
        pm25_data["sensor_id"].dropna().unique().tolist()
    )

    if not sensor_options:
        st.warning("No monitoring sensors are available.")

    else:
        selected_sensor = st.selectbox(
            "Monitoring sensor",
            sensor_options,
            format_func=lambda value: str(value),
            key="phase8b_sensor",
        )

        forecast_input = pm25_data[
            pm25_data["sensor_id"] == selected_sensor
        ].copy()

        if st.button(
            "Generate multi-day PM2.5 forecast",
            type="primary",
            key="phase8b_run",
        ):
            try:
                with st.spinner(
                    "Evaluating historical performance and forecasting "
                    "future daily levels..."
                ):
                    phase8b_result = forecast_station(
                        forecast_input,
                        horizon=forecast_horizon,
                    )

                # Store the result separately from the widget key.
                st.session_state["phase8b_result"] = phase8b_result
                st.session_state["phase8b_result_sensor"] = selected_sensor

            except Exception as exc:
                st.session_state.pop("phase8b_result", None)
                st.session_state.pop("phase8b_result_sensor", None)

                st.error(
                    f"Multi-day forecasting failed: {exc}"
                )

        phase8b_result = st.session_state.get("phase8b_result")
        result_sensor = st.session_state.get("phase8b_result_sensor")

        # Display results only for the currently selected sensor.
        if (
            phase8b_result is not None
            and result_sensor == selected_sensor
        ):
            st.caption(phase8b_result["message"])

            forecast_table = phase8b_result["forecasts"]
            evaluation_table = phase8b_result["evaluation"]
            validation_table = phase8b_result["validation"]

            if forecast_table.empty:
                st.warning(
                    "Insufficient continuous daily history for this sensor. "
                    "At least 45 usable supervised days are required."
                )

            else:
                latest_metrics = evaluation_table.iloc[0]

                m1, m2, m3 = st.columns(3)

                m1.metric(
                    "Holdout MAE",
                    f"{latest_metrics['MAE']:.2f} "
                    f"{latest_metrics['unit']}",
                )

                m2.metric(
                    "Holdout RMSE",
                    f"{latest_metrics['RMSE']:.2f} "
                    f"{latest_metrics['unit']}",
                )

                m3.metric(
                    "Beats persistence baseline",
                    "Yes" if latest_metrics["beats_persistence"] else "No",
                )

                display_dataframe(
                    evaluation_table,
                    use_container_width=True,
                    hide_index=True,
                )

                if not validation_table.empty:
                    validation_chart = validation_table.melt(
                        id_vars=["date"],
                        value_vars=["actual", "predicted"],
                        var_name="series",
                        value_name="PM2.5",
                    )

                    fig_validation = px.line(
                        validation_chart,
                        x="date",
                        y="PM2.5",
                        color="series",
                        title="Chronological holdout: actual vs predicted",
                    )

                    render_plotly_chart(
                        fig_validation,
                        use_container_width=True,
                    )

                fig_forecast = px.line(
                    forecast_table,
                    x="forecast_date",
                    y="predicted_value",
                    markers=True,
                    title="Future daily PM2.5 estimate",
                )

                fig_forecast.add_scatter(
                    x=forecast_table["forecast_date"],
                    y=forecast_table["upper_90"],
                    mode="lines",
                    line={"width": 0},
                    showlegend=False,
                    name="Upper range",
                )

                fig_forecast.add_scatter(
                    x=forecast_table["forecast_date"],
                    y=forecast_table["lower_90"],
                    mode="lines",
                    fill="tonexty",
                    line={"width": 0},
                    name="Empirical 90% error range",
                )

                render_plotly_chart(
                    fig_forecast,
                    use_container_width=True,
                )

                display_dataframe(
                    forecast_table,
                    use_container_width=True,
                    hide_index=True,
                )

                st.download_button(
                    "Download multi-day forecast CSV",
                    forecast_table.to_csv(index=False).encode("utf-8"),
                    file_name="aeropulse_pm25_multiday_forecast.csv",
                    mime="text/csv",
                    key="phase8b_download",
                )


available = prepared[
    prepared["pollutant"].isin(
        ["pm25", "pm10"]
    )
].copy()


if available.empty:

    st.warning(
        "No PM2.5 or PM10 observations found."
    )

    st.stop()


# --------------------------------------------------
# FORECAST CONFIGURATION
# --------------------------------------------------

st.subheader("1. Forecast Configuration")

pollutant = st.selectbox(
    "Select Pollutant",
    sorted(
        available["pollutant"].dropna().unique()
    ),
)

units = sorted(
    available.loc[
        available["pollutant"] == pollutant,
        "unit",
    ].dropna().unique()
)

if not units:

    st.warning(
        "No measurement units available."
    )

    st.stop()


unit = st.selectbox(
    "Measurement Unit",
    units,
)


selected_data = available[
    (available["pollutant"] == pollutant)
    & (available["unit"] == unit)
]


# --------------------------------------------------
# DATASET METRICS
# --------------------------------------------------

a, b, c = st.columns(3)

a.metric(
    "OpenAQ Observations",
    f"{len(available):,}",
)

b.metric(
    "Monitoring Sensors",
    selected_data["sensor_id"].nunique(),
)

c.metric(
    "Selected Pollutant",
    pollutant.upper(),
)

st.caption(
    "Measurements are aggregated into hourly averages. "
    "Missing hours are not interpolated."
)

st.divider()


# --------------------------------------------------
# RUN EXPERIMENT
# --------------------------------------------------

st.subheader("2. Train and Evaluate Models")

if st.button(
    "Run Experimental Forecasting",
    type="primary",
):

    try:

        with st.spinner(
            "Training and evaluating forecasting models..."
        ):

            result = run_experiment(
                available,
                pollutant,
                unit,
            )

        st.session_state["phase4b_result"] = result

        st.session_state["phase4b_selection"] = (
            pollutant,
            unit,
        )

        st.success(
            "Forecasting and model evaluation completed."
        )

    except Exception as exc:

        st.session_state.pop(
            "phase4b_result",
            None,
        )

        st.error(str(exc))


# --------------------------------------------------
# DISPLAY RESULTS
# --------------------------------------------------

result = st.session_state.get(
    "phase4b_result"
)

selection = st.session_state.get(
    "phase4b_selection"
)


if (
    result is not None
    and selection == (pollutant, unit)
):

    st.divider()

    # Model statistics
    st.subheader(
        "3. Model Evaluation Summary"
    )

    m1, m2, m3 = st.columns(3)

    m1.metric(
        "Eligible Sensors",
        result["eligible_sensors"],
    )

    m2.metric(
        "Training Samples",
        f'{result["training_rows"]:,}',
    )

    m3.metric(
        "Testing Samples",
        f'{result["testing_rows"]:,}',
    )

    # Model comparison
    st.subheader(
        "4. Model Performance Comparison"
    )

    display_dataframe(
        result["metrics"].round(4),
        use_container_width=True,
        hide_index=True,
    )

    if result["best_model"] is not None:

        st.success(
            f"Lowest RMSE model: {result['best_model']}"
        )

    st.caption(
        "MAE and RMSE are measured in the selected "
        "pollutant unit. Lower values indicate smaller "
        "prediction errors. R² can be negative."
    )

    # Error visualization
    fig_metrics = px.bar(
        result["metrics"],
        x="Model",
        y="RMSE",
        color="Model",
        title="RMSE Model Comparison",
    )

    render_plotly_chart(
        fig_metrics,
        use_container_width=True,
    )

    # Actual vs predicted
    st.subheader(
        "5. Actual vs Predicted Values"
    )

    comparison = result["comparison"]

    chart_data = comparison.melt(
        id_vars="Test Sample",
        var_name="Series",
        value_name="Concentration",
    )

    fig_comparison = px.line(
        chart_data,
        x="Test Sample",
        y="Concentration",
        color="Series",
        title=(
            f"{pollutant.upper()} "
            "Actual vs Predicted"
        ),
    )

    render_plotly_chart(
        fig_comparison,
        use_container_width=True,
    )

    # Download evaluation report
    st.download_button(
        "Download Model Evaluation CSV",
        result["metrics"].to_csv(
            index=False
        ).encode("utf-8"),
        file_name="aeropulse_model_evaluation.csv",
        mime="text/csv",
    )

    # Forecasts
    st.subheader(
        "6. Next-Hour Experimental Predictions"
    )

    forecasts = result["forecasts"]

    if forecasts.empty:

        st.info(
            "No sensor has enough recent consecutive "
            "hourly data for forecasting."
        )

    else:

        display_dataframe(
            forecasts,
            use_container_width=True,
            hide_index=True,
        )

        st.download_button(
            "Download Forecast CSV",
            forecasts.to_csv(
                index=False
            ).encode("utf-8"),
            file_name="aeropulse_experimental_forecasts.csv",
            mime="text/csv",
        )

    st.warning(
        "Predictions are experimental research estimates. "
        "They should not be interpreted as official forecasts "
        "or used independently for health decisions."
    )

else:

    st.info(
        "Select PM2.5 or PM10 and click "
        "'Run Experimental Forecasting' to begin."
    )

# ============================================================
# PHASE 10C — ADVANCED FORECAST INSIGHTS
# ============================================================

st.divider()

st.header("Advanced Forecast Insights")

st.caption(
    "Understand recent observed context, empirical forecast ranges, "
    "and historical model reliability for the Phase 8B daily forecast."
)

st.info(
    "This section explains existing forecasts; it does not train a new model. "
    "Reliability labels are heuristic summaries of chronological holdout "
    "performance and empirical error-range width, not probabilities or "
    "calibrated confidence scores."
)

from modules.forecast_insights import build_forecast_insights

phase10c_result = st.session_state.get("phase8b_result")
phase10c_sensor = st.session_state.get("phase8b_result_sensor")

if phase10c_result is None:
    st.info(
        "Generate a Phase 8B multi-day PM2.5 forecast above "
        "to view its advanced insights here."
    )

else:
    phase10c_forecasts = phase10c_result.get(
        "forecasts", pd.DataFrame()
    )
    phase10c_evaluation = phase10c_result.get(
        "evaluation", pd.DataFrame()
    )

    if phase10c_forecasts.empty:
        st.warning(
            "Advanced forecast insights are unavailable because "
            "the selected sensor does not have enough daily history."
        )

    else:
        phase10c_observations = prepared[
            prepared["sensor_id"] == phase10c_sensor
        ].copy()

        try:
            phase10c_insights = build_forecast_insights(
                phase10c_forecasts,
                phase10c_evaluation,
                phase10c_observations,
            )

            phase10c_table = phase10c_insights["forecasts"]

            if phase10c_table.empty:
                st.warning(phase10c_insights["message"])

            else:
                st.caption(phase10c_insights["message"])

                reliability = phase10c_table[
                    "historical_reliability"
                ].iloc[0]

                direction = phase10c_table[
                    "forecast_vs_recent_baseline"
                ].iloc[0]

                latest_insight = phase10c_table.iloc[0]

                i1, i2, i3 = st.columns(3)

                i1.metric(
                    "Historical reliability",
                    reliability,
                )

                i2.metric(
                    "First forecast vs recent baseline",
                    direction,
                )

                if pd.notna(
                    latest_insight["empirical_range_width"]
                ):
                    i3.metric(
                        "First forecast range width",
                        f"{latest_insight['empirical_range_width']:.2f} "
                        f"{latest_insight['unit']}",
                    )
                else:
                    i3.metric(
                        "First forecast range width",
                        "Unavailable",
                    )

                insight_dates = phase10c_table[
                    "forecast_date"
                ].tolist()

                selected_insight_date = st.selectbox(
                    "Forecast date to explain",
                    insight_dates,
                    format_func=lambda value: (
                        pd.Timestamp(value).strftime("%d %b %Y UTC")
                    ),
                    key="phase10c_explanation_date",
                )

                selected_insight = phase10c_table[
                    phase10c_table["forecast_date"]
                    == selected_insight_date
                ].iloc[0]

                st.subheader(
                    "Why this forecast is being presented this way"
                )

                st.write(selected_insight["explanation"])

                st.write(
                    "Forecast direction: **"
                    + selected_insight["forecast_vs_recent_baseline"]
                    + "**"
                )

                st.write(
                    "Historical reliability: **"
                    + selected_insight["historical_reliability"]
                    + "**"
                )

                context_columns = [
                    "forecast_date",
                    "predicted_value",
                    "lower_90",
                    "upper_90",
                    "empirical_range_width",
                    "empirical_range_width_percent",
                    "recent_7_observed_day_mean",
                    "preceding_7_observed_day_mean",
                    "recent_change_percent",
                    "recent_variability_cv_percent",
                    "MAE",
                    "RMSE",
                    "persistence_MAE",
                    "beats_persistence",
                    "training_days",
                    "test_days",
                    "forecast_vs_recent_baseline",
                    "historical_reliability",
                ]

                context_columns = [
                    column
                    for column in context_columns
                    if column in phase10c_table.columns
                ]

                display_dataframe(
                    phase10c_table[context_columns],
                    use_container_width=True,
                    hide_index=True,
                )

                phase10c_chart = px.line(
                    phase10c_table,
                    x="forecast_date",
                    y="predicted_value",
                    markers=True,
                    title=(
                        "Forecast with empirical holdout-error range"
                    ),
                    labels={
                        "forecast_date": "Forecast date (UTC)",
                        "predicted_value": (
                            "Predicted concentration "
                            f"({phase10c_table['unit'].iloc[0]})"
                        ),
                    },
                )

                phase10c_chart.add_scatter(
                    x=phase10c_table["forecast_date"],
                    y=phase10c_table["upper_90"],
                    mode="lines",
                    line={"width": 0},
                    showlegend=False,
                    name="Upper empirical range",
                )

                phase10c_chart.add_scatter(
                    x=phase10c_table["forecast_date"],
                    y=phase10c_table["lower_90"],
                    mode="lines",
                    line={"width": 0},
                    fill="tonexty",
                    name="Empirical holdout-error range",
                )

                render_plotly_chart(
                    phase10c_chart,
                    use_container_width=True,
                )

                st.download_button(
                    "Download advanced forecast insights CSV",
                    data=phase10c_table.to_csv(
                        index=False
                    ).encode("utf-8"),
                    file_name=(
                        "aeropulse_advanced_forecast_insights.csv"
                    ),
                    mime="text/csv",
                    key="phase10c_download_insights",
                )

        except Exception as phase10c_error:
            st.error(
                "Advanced forecast insights could not be generated: "
                f"{phase10c_error}"
            )


with st.expander(
    "Forecast insight methodology and limitations"
):
    st.markdown(
        "- Recent context compares up to seven observed daily means with "
        "up to seven preceding observed daily means. Missing dates are not filled.\n"
        "- Forecast direction is compared with the recent observed daily mean; "
        "a 10% difference is used as the above/below screening boundary.\n"
        "- The displayed range is based on the 90th percentile of absolute "
        "chronological holdout errors from the existing forecasting model. "
        "It is an empirical error range, not a calibrated 90% probability interval.\n"
        "- Historical reliability labels use training days, test days, "
        "performance against a persistence baseline, and relative range width. "
        "They are transparent heuristics, not statistical confidence levels.\n"
        "- The existing model uses recent daily lags, rolling statistics, "
        "weekday, and annual calendar features. It does not use aligned future "
        "weather data or identify pollution sources.\n"
        "- Forecasts are experimental estimates, not official AQI forecasts, "
        "regulatory determinations, or health advice."
    )
