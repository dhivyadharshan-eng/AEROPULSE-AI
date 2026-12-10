
"""AEROPULSE AI — Phase 4B and 4E
Experimental forecasting and model evaluation.

Uses real OpenAQ observations only.
"""

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

from modules.openaq_preparation import (
    load_raw_openaq,
    prepare_openaq_observations,
)

from modules.model_evaluation import (
    calculate_metrics,
    compare_models,
    build_prediction_comparison,
    get_best_model,
)


st.set_page_config(
    page_title="AI Prediction | AEROPULSE AI",
    page_icon="🤖",
    layout="wide",
)

st.title("🤖 Experimental Air Quality Forecasting")

st.caption(
    "Phase 4B — Forecasting | Phase 4E — Model Evaluation"
)

st.warning(
    "Experimental predictions only. These estimates are not "
    "official AQI forecasts or public-health advice."
)

st.info(
    "Only real OpenAQ observations are used. Virtual IoT readings, "
    "historical CSV uploads and existing predictions are excluded. "
    "The original database is not modified."
)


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

    return (
        data.set_index("timestamp")["value"]
        .resample("h")
        .mean()
    )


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
        ).copy()

        if len(supervised) < 48:
            continue

        split = int(len(supervised) * 0.8)

        if split < 24 or len(supervised) - split < 8:
            continue

        train_parts.append(supervised.iloc[:split])
        test_parts.append(supervised.iloc[split:])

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
            "Insufficient hourly history. At least 72 valid "
            "hourly measurements and sufficient supervised "
            "samples are required per sensor."
        )

    train = pd.concat(train_parts).sort_index()
    test = pd.concat(test_parts).sort_index()

    X_train = train[FEATURES]
    y_train = train["target"]

    X_test = test[FEATURES]
    y_test = test["target"]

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

    results = {}
    predictions = {}

    for name, model in models.items():

        model.fit(X_train, y_train)

        predicted = model.predict(X_test)

        results[name] = calculate_metrics(
            y_test,
            predicted,
        )

        predictions[name] = predicted

    # Persistence baseline.
    baseline = X_test["lag_0"].to_numpy()

    results["Persistence Baseline"] = calculate_metrics(
        y_test,
        baseline,
    )

    predictions["Persistence Baseline"] = baseline

    # Refit ML models using all historical supervised data.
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
                model.predict(item["features"])[0]
            )

            forecasts.append({
                "sensor_id": item["sensor_id"],
                "model": name,
                "last_observation_hour":
                    item["last_observation_hour"],
                "forecast_hour": (
                    item["last_observation_hour"]
                    + pd.Timedelta(hours=1)
                ),
                "predicted_value": max(0.0, estimate),
            })

    # Model comparison.
    metrics = compare_models(results)

    # Preserve test timestamps.
    comparison = pd.DataFrame({
        "Timestamp": test.index,
        "Actual": y_test.to_numpy(),
    })

    for name, predicted in predictions.items():
        comparison[name] = predicted

    return {
        "metrics": metrics,
        "forecasts": pd.DataFrame(forecasts),
        "comparison": comparison,
        "results": results,
        "eligible_sensors": eligible_sensors,
        "training_rows": len(train),
        "testing_rows": len(test),
    }


# --------------------------------------------------
# LOAD REAL OPENAQ DATA
# --------------------------------------------------

try:

    with st.spinner("Loading real OpenAQ observations..."):

        raw = load_raw_openaq()

        prepared = prepare_openaq_observations(raw)

except Exception as exc:

    st.error(f"Could not load OpenAQ data: {exc}")
    st.stop()


if prepared.empty:

    st.warning("No usable real OpenAQ observations available.")
    st.stop()


available = prepared[
    prepared["pollutant"].isin(["pm25", "pm10"])
].copy()


if available.empty:

    st.warning("No PM2.5 or PM10 observations available.")
    st.stop()


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

st.subheader("1. Forecast Configuration")

pollutant = st.selectbox(
    "Select pollutant",
    sorted(available["pollutant"].unique()),
)

units = sorted(
    available.loc[
        available["pollutant"] == pollutant,
        "unit",
    ].dropna().unique()
)

if not units:

    st.warning("No measurement units available.")
    st.stop()


unit = st.selectbox(
    "Select measurement unit",
    units,
)

sensor_count = available[
    (available["pollutant"] == pollutant)
    & (available["unit"] == unit)
]["sensor_id"].nunique()


a, b, c = st.columns(3)

a.metric(
    "Real OpenAQ records",
    f"{len(available):,}",
)

b.metric(
    "Selected sensors",
    sensor_count,
)

c.metric(
    "Selected pollutant",
    pollutant.upper(),
)


st.caption(
    "Hourly means are used. Missing hours are not interpolated."
)


# --------------------------------------------------
# RUN FORECAST
# --------------------------------------------------

st.divider()

st.subheader("2. Train and Evaluate Models")

if st.button(
    "Run Experimental Forecasting",
    type="primary",
):

    try:

        with st.spinner(
            "Training models and evaluating performance..."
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

        st.success("Model evaluation completed.")

    except Exception as exc:

        st.session_state.pop(
            "phase4b_result",
            None,
        )

        st.error(str(exc))


result = st.session_state.get(
    "phase4b_result"
)

selection = st.session_state.get(
    "phase4b_selection"
)


# --------------------------------------------------
# RESULTS
# --------------------------------------------------

if result is not None and selection == (pollutant, unit):

    st.divider()

    st.subheader("3. Model Evaluation — Phase 4E")

    m1, m2, m3 = st.columns(3)

    m1.metric(
        "Eligible sensors",
        result["eligible_sensors"],
    )

    m2.metric(
        "Training samples",
        f'{result["training_rows"]:,}',
    )

    m3.metric(
        "Testing samples",
        f'{result["testing_rows"]:,}',
    )

    st.markdown("### Model Performance Comparison")

    metrics = result["metrics"]

    st.dataframe(
        metrics.round(4),
        use_container_width=True,
        hide_index=True,
    )

    best_model = get_best_model(metrics)

    if best_model:

        st.success(
            f"Best model by RMSE: {best_model}"
        )

    st.caption(
        "Lower MAE and RMSE indicate smaller prediction errors. "
        "Higher R² indicates better explanatory performance."
    )

    # ----------------------------------------------
    # ACTUAL VS PREDICTED
    # ----------------------------------------------

    st.subheader("4. Actual vs Predicted Values")

    comparison = result["comparison"]

    chart_data = comparison.melt(
        id_vars=["Timestamp", "Actual"],
        var_name="Model",
        value_name="Predicted",
        value_vars=[
            column for column in comparison.columns
            if column not in ["Timestamp", "Actual"]
        ],
    )

    actual_data = comparison[
        ["Timestamp", "Actual"]
    ].copy()

    actual_data["Model"] = "Actual"

    actual_data = actual_data.rename(
        columns={"Actual": "Predicted"}
    )

    chart_data = pd.concat(
        [chart_data, actual_data],
        ignore_index=True,
    )

    fig = px.line(
        chart_data,
        x="Timestamp",
        y="Predicted",
        color="Model",
        title=f"{pollutant.upper()} — Model Test Comparison",
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
    )

    # ----------------------------------------------
    # ERROR ANALYSIS
    # ----------------------------------------------

    st.subheader("5. Prediction Error Analysis")

    model_options = [
        name for name in comparison.columns
        if name not in ["Timestamp", "Actual"]
    ]

    selected_model = st.selectbox(
        "Select model for error analysis",
        model_options,
    )

    error_report = build_prediction_comparison(
        comparison["Actual"],
        comparison[selected_model],
        comparison["Timestamp"],
    )

    e1, e2 = st.columns(2)

    e1.metric(
        "Mean Absolute Error",
        f'{error_report["Absolute Error"].mean():.3f}',
    )

    e2.metric(
        "Maximum Absolute Error",
        f'{error_report["Absolute Error"].max():.3f}',
    )

    error_fig = px.line(
        error_report,
        x="Timestamp",
        y="Error",
        title=f"{selected_model} — Prediction Errors",
    )

    st.plotly_chart(
        error_fig,
        use_container_width=True,
    )

    # ----------------------------------------------
    # FORECASTS
    # ----------------------------------------------

    st.subheader("6. Next-Hour Experimental Estimates")

    forecasts = result["forecasts"]

    if forecasts.empty:

        st.info(
            "No sensor has enough recent consecutive hourly data."
        )

    else:

        st.dataframe(
            forecasts,
            use_container_width=True,
            hide_index=True,
        )

        st.download_button(
            "Download Experimental Forecasts",

            forecasts.to_csv(
                index=False
            ).encode("utf-8"),

            file_name="aeropulse_experimental_forecasts.csv",

            mime="text/csv",
        )

    # ----------------------------------------------
    # DOWNLOAD REPORTS
    # ----------------------------------------------

    st.subheader("7. Download Evaluation Reports")

    st.download_button(
        "Download Model Comparison CSV",

        metrics.to_csv(
            index=False
        ).encode("utf-8"),

        file_name="aeropulse_model_comparison.csv",

        mime="text/csv",
    )

    st.download_button(
        "Download Prediction Error Report",

        error_report.to_csv(
            index=False
        ).encode("utf-8"),

        file_name="aeropulse_prediction_errors.csv",

        mime="text/csv",
    )

    st.download_button(
        "Download Actual vs Predicted Report",

        comparison.to_csv(
            index=False
        ).encode("utf-8"),

        file_name="aeropulse_actual_vs_predicted.csv",

        mime="text/csv",
    )

    st.warning(
        "All forecasts are experimental. Historical performance "
        "does not guarantee future accuracy. These results are "
        "not official air-quality forecasts."
    )

else:

    st.info(
        "Select PM2.5 or PM10 and click Run Experimental "
        "Forecasting to begin model evaluation."
    )
