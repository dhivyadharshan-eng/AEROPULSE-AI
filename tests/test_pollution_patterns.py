
import pandas as pd
import pytest

from modules.pollution_patterns import analyze_pollution_patterns


def _observations(days=5):
    rows = []
    start = pd.Timestamp("2026-01-01T00:00:00Z")

    for day in range(days):
        for hour in range(6):
            value = 10.0 + day + (20.0 if hour == 4 else 0.0)

            rows.append({
                "station": "Station A",
                "timestamp": start + pd.Timedelta(
                    days=day,
                    hours=hour,
                ),
                "pollutant": "pm25",
                "unit": "µg/m³",
                "value": value,
            })

    return pd.DataFrame(rows)


def test_detects_recurring_peak_hour_and_daily_trend():
    result = analyze_pollution_patterns(
        _observations(),
        pollutant="pm25",
        window_days=30,
        minimum_observations=10,
    )

    assert len(result["stations"]) == 1

    row = result["stations"].iloc[0]

    assert row["recurring_peak_hour_utc"] == 4
    assert row["recurring_peak_share_percent"] == pytest.approx(100.0)
    assert row["trend"] == "Gradually increasing"

    assert not result["hourly_profile"].empty
    assert not result["weekday_profile"].empty
    assert not result["daily_profile"].empty


def test_empty_input_returns_explanatory_result():
    result = analyze_pollution_patterns(pd.DataFrame())

    assert result["stations"].empty
    assert "No real OpenAQ" in result["message"]


def test_minimum_observation_filter():
    result = analyze_pollution_patterns(
        _observations(),
        minimum_observations=1000,
    )

    assert result["stations"].empty
    assert "minimum observation" in result["message"]


def test_rejects_invalid_window():
    with pytest.raises(ValueError, match="window_days"):
        analyze_pollution_patterns(
            _observations(),
            window_days=0,
        )


def test_rejects_missing_required_columns():
    with pytest.raises(ValueError, match="missing required columns"):
        analyze_pollution_patterns(
            pd.DataFrame({"station": ["A"]})
        )
