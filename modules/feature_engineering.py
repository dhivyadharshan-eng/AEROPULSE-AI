
import numpy as np
import pandas as pd


def create_time_features(df):

    if df.empty:
        return df.copy()

    data = df.copy()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        utc=True
    )

    data = data.sort_values(
        ["sensor_id", "timestamp"]
    )

    data["hour"] = data["timestamp"].dt.hour

    data["day"] = data["timestamp"].dt.day

    data["month"] = data["timestamp"].dt.month

    data["day_of_week"] = (
        data["timestamp"].dt.dayofweek
    )

    data["is_weekend"] = (
        data["day_of_week"] >= 5
    ).astype(int)

    data["hour_sin"] = np.sin(
        2 * np.pi * data["hour"] / 24
    )

    data["hour_cos"] = np.cos(
        2 * np.pi * data["hour"] / 24
    )

    data["month_sin"] = np.sin(
        2 * np.pi * data["month"] / 12
    )

    data["month_cos"] = np.cos(
        2 * np.pi * data["month"] / 12
    )

    grouped = data.groupby("sensor_id")["value"]

    data["lag_1"] = grouped.shift(1)

    data["lag_3"] = grouped.shift(3)

    data["lag_6"] = grouped.shift(6)

    data["rolling_mean_3"] = (
        data.groupby("sensor_id")["value"]
        .transform(
            lambda s: s.shift(1).rolling(3).mean()
        )
    )

    data["rolling_mean_6"] = (
        data.groupby("sensor_id")["value"]
        .transform(
            lambda s: s.shift(1).rolling(6).mean()
        )
    )

    return data


def save_features(
    df,
    path="data/features/openaq_features.csv"
):

    from pathlib import Path

    destination = Path(path)

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(destination, index=False)

    return str(destination)
