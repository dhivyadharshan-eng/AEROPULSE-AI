
import pandas as pd
import numpy as np
import joblib

from pathlib import Path

from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


FEATURES = [
    "lag_1",
    "lag_2",
    "lag_3",
    "rolling_mean_3",
    "rolling_mean_7",
    "day_of_week",
    "month"
]


def prepare_daily_data(df):

    if df.empty:
        return pd.DataFrame()

    data = df[
        df["pollutant"].str.lower() == "pm25"
    ].copy()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        utc=True
    )

    data["date"] = data["timestamp"].dt.floor("D")

    daily = (
        data.groupby(
            ["location_id", "date"]
        )["value"]
        .mean()
        .reset_index()
    )

    daily = daily.sort_values(
        ["location_id", "date"]
    )

    frames = []

    for station_id, group in daily.groupby("location_id"):

        group = group.copy()

        # A gap in days must not be treated as an adjacent day.
        group = group.set_index("date").asfreq("D")

        group["location_id"] = station_id

        group["target"] = group["value"].shift(-1)

        group["lag_1"] = group["value"].shift(0)
        group["lag_2"] = group["value"].shift(1)
        group["lag_3"] = group["value"].shift(2)

        group["rolling_mean_3"] = (
            group["value"]
            .rolling(3, min_periods=3)
            .mean()
        )

        group["rolling_mean_7"] = (
            group["value"]
            .rolling(7, min_periods=7)
            .mean()
        )

        group["day_of_week"] = group.index.dayofweek
        group["month"] = group.index.month

        group = group.reset_index()

        frames.append(group)

    result = pd.concat(
        frames,
        ignore_index=True
    )

    return result.dropna(
        subset=FEATURES + ["target"]
    )


def train_models(df):

    data = prepare_daily_data(df)

    if len(data) < 30:
        raise ValueError(
            "At least 30 valid supervised daily samples "
            "are required for this initial experiment."
        )

    data = data.sort_values("date")

    split = int(len(data) * 0.8)

    train = data.iloc[:split]
    test = data.iloc[split:]

    X_train = train[FEATURES]
    X_test = test[FEATURES]

    y_train = train["target"]
    y_test = test["target"]

    models = {

        "Linear Regression": LinearRegression(),

        "Random Forest": RandomForestRegressor(
            n_estimators=200,
            max_depth=8,
            random_state=42,
            n_jobs=-1
        )

    }

    results = {}

    Path("models").mkdir(
        parents=True,
        exist_ok=True
    )

    for name, model in models.items():

        model.fit(X_train, y_train)

        predictions = model.predict(X_test)

        results[name] = {

            "model": model,

            "mae": mean_absolute_error(
                y_test, predictions
            ),

            "rmse": np.sqrt(
                mean_squared_error(
                    y_test, predictions
                )
            ),

            "r2": r2_score(
                y_test, predictions
            )

        }

        joblib.dump(
            model,
            f"models/{name.lower().replace(' ', '_')}.joblib"
        )

    return results
