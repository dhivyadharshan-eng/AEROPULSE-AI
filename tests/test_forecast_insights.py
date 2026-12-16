
import pandas as pd
import pytest

from modules.forecast_insights import build_forecast_insights


def sample_inputs():
    forecasts = pd.DataFrame([{
        "sensor_id": 1,
        "pollutant": "pm25",
        "unit": "ug/m3",
        "forecast_date": "2026-02-01T00:00:00Z",
        "predicted_value": 20.0,
        "lower_90": 16.0,
        "upper_90": 24.0,
    }])

    evaluation = pd.DataFrame([{
        "sensor_id": 1,
        "pollutant": "pm25",
        "unit": "ug/m3",
        "training_days": 90,
        "test_days": 12,
        "MAE": 2.0,
        "RMSE": 3.0,
        "persistence_MAE": 3.0,
        "beats_persistence": True,
    }])

    observations = pd.DataFrame([
        {
            "sensor_id": 1,
            "pollutant": "pm25",
            "unit": "ug/m3",
            "timestamp": (
                pd.Timestamp("2026-01-01", tz="UTC")
                + pd.Timedelta(days=day)
            ),
            "value": 10.0 + day * 0.2,
        }
        for day in range(14)
    ])

    return forecasts, evaluation, observations


def test_builds_forecast_context_and_reliability():
    forecasts, evaluation, observations = sample_inputs()

    result = build_forecast_insights(
        forecasts, evaluation, observations
    )

    row = result["forecasts"].iloc[0]

    assert row["historical_reliability"] == (
        "Higher historical reliability"
    )
    assert row["forecast_vs_recent_baseline"] == (
        "Above recent baseline"
    )
    assert row["empirical_range_width"] == pytest.approx(8.0)
    assert "persistence baseline" in row["explanation"]


def test_empty_forecasts_return_message():
    forecasts, evaluation, observations = sample_inputs()

    result = build_forecast_insights(
        pd.DataFrame(), evaluation, observations
    )

    assert result["forecasts"].empty
    assert "No forecast rows" in result["message"]


def test_missing_columns_raise_clear_error():
    forecasts, evaluation, observations = sample_inputs()

    with pytest.raises(ValueError, match="Forecasts missing columns"):
        build_forecast_insights(
            pd.DataFrame({"sensor_id": [1]}),
            evaluation,
            observations,
        )


def test_non_beating_model_is_not_high_reliability():
    forecasts, evaluation, observations = sample_inputs()

    evaluation.loc[0, "beats_persistence"] = False

    result = build_forecast_insights(
        forecasts, evaluation, observations
    )

    assert result["forecasts"].iloc[0]["historical_reliability"] == (
        "Lower historical reliability"
    )
