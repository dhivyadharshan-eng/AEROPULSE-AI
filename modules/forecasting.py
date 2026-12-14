"""Phase 8B: leakage-aware multi-day PM2.5 forecasting.

Only caller-supplied observations are used. This module never reads or writes
the database and never mixes source classes. Missing calendar days are not
interpolated. Confidence bands are empirical holdout-error intervals, not
probabilistic guarantees.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline


REQUIRED = {"timestamp", "value", "pollutant", "unit", "sensor_id"}


def _daily_series(group: pd.DataFrame) -> pd.Series:
    frame = group.copy()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce", utc=True)
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame.dropna(subset=["timestamp", "value"])
    frame = frame[frame["value"] >= 0]
    if frame.empty:
        return pd.Series(dtype=float)
    daily = frame.set_index("timestamp")["value"].resample("D").mean()
    return daily


def _features(series: pd.Series) -> pd.DataFrame:
    x = pd.DataFrame(index=series.index)
    for lag in (1, 2, 3, 7):
        x[f"lag_{lag}"] = series.shift(lag)
    x["rolling_mean_7"] = series.shift(1).rolling(7, min_periods=5).mean()
    x["rolling_std_7"] = series.shift(1).rolling(7, min_periods=5).std()
    x["day_of_week"] = x.index.dayofweek
    x["day_of_year_sin"] = np.sin(2 * np.pi * x.index.dayofyear / 365.25)
    x["day_of_year_cos"] = np.cos(2 * np.pi * x.index.dayofyear / 365.25)
    x["target"] = series
    return x.replace([np.inf, -np.inf], np.nan)


def forecast_station(
    observations: pd.DataFrame,
    horizon: int = 7,
    minimum_days: int = 45,
    random_state: int = 42,
) -> dict:
    """Evaluate chronologically and recursively forecast each sensor group."""
    if observations is None or observations.empty:
        return {"forecasts": pd.DataFrame(), "evaluation": pd.DataFrame(),
                "message": "No observations are available."}
    missing = REQUIRED - set(observations.columns)
    if missing:
        raise ValueError(f"Missing forecasting columns: {sorted(missing)}")
    if not 1 <= int(horizon) <= 14:
        raise ValueError("Forecast horizon must be between 1 and 14 days.")

    data = observations.copy()
    data["timestamp"] = pd.to_datetime(data["timestamp"], errors="coerce", utc=True)
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    data["pollutant"] = data["pollutant"].astype(str).str.lower().str.strip()
    data["unit"] = data["unit"].fillna("unknown").astype(str)
    data = data.replace([np.inf, -np.inf], np.nan).dropna(
        subset=["timestamp", "value", "sensor_id", "pollutant"]
    )
    data = data[data["value"] >= 0]

    forecast_rows, evaluation_rows, validation_rows = [], [], []
    group_cols = ["sensor_id", "pollutant", "unit"]
    for key, group in data.groupby(group_cols, dropna=False):
        station_name = (
            str(group["station"].dropna().iloc[0])
            if "station" in group and group["station"].notna().any()
            else str(key[0])
        )
        city_name = (
            str(group["city"].dropna().iloc[0])
            if "city" in group and group["city"].notna().any()
            else ""
        )
        daily = _daily_series(group).dropna()
        # Use the complete calendar index so lag values mean calendar days.
        if daily.empty:
            continue
        daily = daily.reindex(pd.date_range(daily.index.min(), daily.index.max(), freq="D", tz="UTC"))
        supervised = _features(daily).dropna(subset=[
            "lag_1", "lag_2", "lag_3", "lag_7", "rolling_mean_7", "target"
        ])
        if len(supervised) < minimum_days:
            continue
        split = max(20, int(len(supervised) * 0.8))
        split = min(split, len(supervised) - 7)
        if split < 15 or len(supervised) - split < 5:
            continue

        feature_cols = [c for c in supervised.columns if c != "target"]
        train, test = supervised.iloc[:split], supervised.iloc[split:]
        model = make_pipeline(
            SimpleImputer(strategy="median"),
            RandomForestRegressor(
                n_estimators=250, min_samples_leaf=2,
                max_features=0.9, random_state=random_state, n_jobs=-1
            ),
        )
        model.fit(train[feature_cols], train["target"])
        predicted = np.maximum(0, model.predict(test[feature_cols]))
        actual = test["target"].to_numpy(dtype=float)
        errors = actual - predicted
        for dt, observed, estimate in zip(test.index, actual, predicted):
            validation_rows.append({
                "sensor_id": key[0], "station": station_name, "city": city_name,
                "pollutant": key[1], "unit": key[2],
                "date": dt, "actual": float(observed), "predicted": float(estimate),
            })
        mae = float(mean_absolute_error(actual, predicted))
        rmse = float(np.sqrt(mean_squared_error(actual, predicted)))
        r2 = float(r2_score(actual, predicted)) if len(actual) > 1 else np.nan
        # Quantile of absolute chronological holdout errors defines the displayed band.
        band = float(np.quantile(np.abs(errors), 0.90))
        baseline = test["lag_1"].to_numpy(dtype=float)
        baseline_mae = float(mean_absolute_error(actual, baseline))
        evaluation_rows.append({
            "sensor_id": key[0], "station": station_name, "city": city_name,
            "pollutant": key[1], "unit": key[2],
            "training_days": len(train), "test_days": len(test),
            "MAE": mae, "RMSE": rmse, "R2": r2,
            "persistence_MAE": baseline_mae,
            "beats_persistence": mae < baseline_mae,
            "holdout_error_p90": band,
        })

        # Refit on all observed history and forecast recursively.
        full_model = make_pipeline(
            SimpleImputer(strategy="median"),
            RandomForestRegressor(
                n_estimators=250, min_samples_leaf=2,
                max_features=0.9, random_state=random_state, n_jobs=-1
            ),
        )
        full = supervised
        full_model.fit(full[feature_cols], full["target"])
        history = daily.copy()
        last_date = history.index.max()
        for step in range(1, int(horizon) + 1):
            target_date = last_date + pd.Timedelta(days=step)
            row = pd.DataFrame(index=pd.DatetimeIndex([target_date]))
            for lag in (1, 2, 3, 7):
                lag_date = target_date - pd.Timedelta(days=lag)
                row[f"lag_{lag}"] = history.get(lag_date, np.nan)
            prior = history.loc[history.index < target_date].tail(7)
            row["rolling_mean_7"] = prior.mean() if prior.notna().sum() >= 5 else np.nan
            row["rolling_std_7"] = prior.std() if prior.notna().sum() >= 5 else np.nan
            row["day_of_week"] = target_date.dayofweek
            row["day_of_year_sin"] = np.sin(2 * np.pi * target_date.dayofyear / 365.25)
            row["day_of_year_cos"] = np.cos(2 * np.pi * target_date.dayofyear / 365.25)
            # A forecast is withheld when lag history is inadequate.
            if row[feature_cols].isna().any(axis=None):
                break
            estimate = max(0.0, float(full_model.predict(row[feature_cols])[0]))
            forecast_rows.append({
                "sensor_id": key[0], "station": station_name, "city": city_name,
                "pollutant": key[1], "unit": key[2],
                "forecast_date": target_date, "predicted_value": estimate,
                "lower_90": max(0.0, estimate - band),
                "upper_90": estimate + band,
                "interval_method": "90th percentile absolute chronological holdout error",
                "model": "Random Forest (recursive daily)",
                "data_source": "OpenAQ observations supplied to model",
            })
            history.loc[target_date] = estimate

    forecasts = pd.DataFrame(forecast_rows)
    evaluation = pd.DataFrame(evaluation_rows)
    return {
        "forecasts": forecasts,
        "evaluation": evaluation,
        "validation": pd.DataFrame(validation_rows),
        "message": (
            "Daily estimates are experimental, not official forecasts. "
            "Weather covariates were not supplied to this model and were not used. "
            "Confidence bands are empirical holdout-error ranges, not guarantees."
        ),
    }
