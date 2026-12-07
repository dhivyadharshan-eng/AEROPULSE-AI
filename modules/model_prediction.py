
import joblib
import pandas as pd

from modules.model_training import (
    FEATURES,
    prepare_daily_data
)


def predict_next_day(df, model_path):

    data = prepare_daily_data(df)

    if data.empty:
        raise ValueError("Insufficient historical data.")

    model = joblib.load(model_path)

    latest = (
        data.sort_values("date")
        .groupby("location_id")
        .tail(1)
    )

    predictions = model.predict(
        latest[FEATURES]
    )

    result = latest[
        ["location_id", "date"]
    ].copy()

    result["target_date"] = (
        result["date"] + pd.Timedelta(days=1)
    )

    result["predicted_pm25"] = predictions

    return result
