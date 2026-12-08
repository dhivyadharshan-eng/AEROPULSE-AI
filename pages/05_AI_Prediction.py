
"""AEROPULSE AI — Phase 4B experimental hourly forecasting.

Uses only real OpenAQ observations.
Predictions are experimental and are not official AQI forecasts.
"""

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from modules.openaq_preparation import (
    load_raw_openaq,
    prepare_openaq_observations,
)

st.set_page_config(
    page_title="AI Prediction | AEROPULSE AI",
    page_icon="🤖",
    layout="wide",
)

st.title("🤖 Experimental Air Quality Forecasting")
st.caption("Phase 4B — Experimental next-hour PM2.5 and PM10 estimation")

st.warning(
    "EXPERIMENTAL MODEL: This prototype uses the currently available "
    "OpenAQ history. Its predictions are research estimates, not official "
    "forecasts or public-health advice."
)

st.info(
    "Only real OpenAQ observations are used. Historical CSV uploads, "
    "Virtual IoT readings, and existing AI predictions are excluded. "
    "The original database is never modified."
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
    """Create hourly means without filling missing measurements."""

    data = group.copy()
    data["timestamp"] = pd.to_datetime(
        data["timestamp"], utc=True, errors="coerce"
    )
    data["value"] = pd.to_numeric(
        data["value"], errors="coerce"
    )

    data = data.dropna(subset=["timestamp", "value"])
    if data.empty:
        return pd.Series(dtype=float)

    hourly = (
        data.set_index("timestamp")["value"]
        .resample("h")
        .mean()
    )

    complete_index = pd.date_range(
        hourly.index.min().floor("h"),
        hourly.index.max().floor("h"),
        freq="h",
        tz="UTC",
    )

    return hourly.reindex(complete_index)


def make_features(hourly):
    """Use current and previous hourly values to estimate next hour."""

    frame = pd.DataFrame(index=hourly.index)

    for lag in range(4):
        frame[f"lag_{lag}"] = hourly.shift(lag)

    frame["rolling_mean_3"] = hourly.rolling(
        3, min_periods=3
    ).mean()

    frame["rolling_mean_6"] = hourly.rolling(
        6, min_periods=6
    ).mean()

    frame["hour_sin"] = np.sin(
        2 * np.pi * frame.index.hour / 24
    )

    frame["hour_cos"] = np.cos(
        2 * np.pi * frame.index.hour / 24
    )

    frame["target"] = hourly.shift(-1)

    return frame


def run_experiment(data, pollutant, unit):
    """Evaluate models chronologically and forecast the next hour."""

    selected = data[
        (data["pollutant"] == pollutant)
        & (data["unit"] == unit)
    ].copy()

    if selected.empty:
        raise ValueError("No observations are available for this selection.")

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
            "Insufficient hourly history for this pollutant and unit. "
            "At least 72 observed hourly values and enough consecutive "
            "hourly samples are required per sensor."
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

        results[name] = {
            "MAE": mean_absolute_error(y_test, predicted),
            "RMSE": np.sqrt(
                mean_squared_error(y_test, predicted)
            ),
            "R2": (
                r2_score(y_test, predicted)
                if len(y_test) > 1 else np.nan
            ),
        }

        predictions[name] = predicted

    # Persistence baseline: next hour equals the latest observed hour.
    baseline = X_test["lag_0"].to_numpy()

    results["Persistence Baseline"] = {
        "MAE": mean_absolute_error(y_test, baseline),
        "RMSE": np.sqrt(
            mean_squared_error(y_test, baseline)
        ),
        "R2": (
            r2_score(y_test, baseline)
            if len(y_test) > 1 else np.nan
        ),
    }

    # Refit each ML model on all available supervised samples.
    all_data = pd.concat([train, test]).sort_index()

    forecasts = []

    for name, model in models.items():

        model.fit(all_data[FEATURES], all_data["target"])

        for item in forecast_rows:

            estimate = float(
                model.predict(item["features"])[0]
            )

            forecasts.append({
                "sensor_id": item["sensor_id"],
                "model": name,
                "last_observation_hour": item["last_observation_hour"],
                "forecast_hour": (
                    item["last_observation_hour"]
                    + pd.Timedelta(hours=1)
                ),
                "predicted_value": max(0.0, estimate),
            })

    metric_rows = [
        {"Model": name, **values}
        for name, values in results.items()
    ]

    metrics = pd.DataFrame(metric_rows).sort_values("RMSE")

    actual = y_test.to_numpy()

    comparison = pd.DataFrame({
        "Actual": actual,
        **predictions,
    })

    return {
        "metrics": metrics,
        "forecasts": pd.DataFrame(forecasts),
        "comparison": comparison,
        "eligible_sensors": eligible_sensors,
        "training_rows": len(train),
        "testing_rows": len(test),
    }


try:
    with st.spinner("Loading real OpenAQ observations..."):
        raw = load_raw_openaq()
        prepared = prepare_openaq_observations(raw)
except Exception as exc:
    st.error(f"Could not load OpenAQ data: {exc}")
    st.stop()

if prepared.empty:
    st.warning("No usable real OpenAQ observations are available.")
    st.stop()

available = prepared[
    prepared["pollutant"].isin(["pm25", "pm10"])
].copy()

if available.empty:
    st.warning("No PM2.5 or PM10 observations are available.")
    st.stop()

st.subheader("1. Forecast Configuration")

pollutant = st.selectbox(
    "Select measurement",
    sorted(available["pollutant"].unique()),
)

units = sorted(
    available.loc[
        available["pollutant"] == pollutant, "unit"
    ].dropna().unique()
)

if not units:
    st.warning("No measurement units are available.")
    st.stop()

unit = st.selectbox("Measurement unit", units)

sensor_count = available[
    (available["pollutant"] == pollutant)
    & (available["unit"] == unit)
]["sensor_id"].nunique()

a, b, c = st.columns(3)
a.metric("Real OpenAQ records", f"{len(available):,}")
b.metric("Selected sensors", sensor_count)
c.metric("Selected pollutant", pollutant.upper())

st.caption(
    "The model aggregates measurements into hourly averages. "
    "Missing hours remain missing; they are not interpolated."
)

st.divider()
st.subheader("2. Train and Evaluate Models")

if st.button("Run Experimental Forecasting", type="primary"):

    try:
        with st.spinner(
            "Building hourly features and evaluating models..."
        ):
            result = run_experiment(
                available, pollutant, unit
            )

        st.session_state["phase4b_result"] = result
        st.session_state["phase4b_selection"] = (
            pollutant, unit
        )

        st.success("Experimental evaluation completed.")

    except Exception as exc:
        st.session_state.pop("phase4b_result", None)
        st.error(str(exc))

result = st.session_state.get("phase4b_result")
selection = st.session_state.get("phase4b_selection")

if result is not None and selection == (pollutant, unit):

    st.subheader("3. Chronological Model Evaluation")

    m1, m2, m3 = st.columns(3)
    m1.metric("Eligible sensors", result["eligible_sensors"])
    m2.metric("Training samples", f"{result['training_rows']:,}")
    m3.metric("Testing samples", f"{result['testing_rows']:,}")

    st.dataframe(
        result["metrics"].round(4),
        use_container_width=True,
        hide_index=True,
    )

    st.caption(
        "MAE and RMSE are measured in the selected pollutant's unit. "
        "Lower errors are better. R² may be negative when predictions "
        "perform worse than a simple mean reference."
    )

    st.subheader("4. Actual vs Predicted Test Values")

    comparison = result["comparison"].copy()
    comparison["Test sample"] = np.arange(1, len(comparison) + 1)

    chart_data = comparison.melt(
        id_vars="Test sample",
        var_name="Series",
        value_name="Concentration",
    )

    fig = px.line(
        chart_data,
        x="Test sample",
        y="Concentration",
        color="Series",
        title=f"{pollutant.upper()} — Chronological Test Comparison",
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("5. Next-Hour Experimental Estimates")

    forecasts = result["forecasts"]

    if forecasts.empty:
        st.info("No sensor has enough recent consecutive hourly data.")
    else:
        st.dataframe(
            forecasts,
            use_container_width=True,
            hide_index=True,
        )

        st.download_button(
            "Download Experimental Forecasts",
            forecasts.to_csv(index=False).encode("utf-8"),
            file_name="aeropulse_experimental_forecasts.csv",
            mime="text/csv",
        )

    st.warning(
        "These estimates are experimental. A chronological holdout "
        "evaluation reduces time leakage, but the short history, limited "
        "stations, and possible measurement gaps prevent claims of "
        "reliable real-world forecasting."
    )

else:
    st.info(
        "Choose PM2.5 or PM10 and click Run Experimental Forecasting "
        "to evaluate the models."
    )
