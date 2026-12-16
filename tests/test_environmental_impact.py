
import pandas as pd
import pytest

from modules.environmental_impact import assess_environmental_impact


@pytest.fixture
def observations():
    return pd.DataFrame(
        [
            {
                "station": "Station A",
                "city": "Chennai",
                "pollutant": "pm25",
                "unit": "µg/m³",
                "timestamp": "2026-12-01T00:00:00Z",
                "value": 20.0,
            },
            {
                "station": "Station A",
                "city": "Chennai",
                "pollutant": "pm25",
                "unit": "µg/m³",
                "timestamp": "2026-12-02T00:00:00Z",
                "value": 80.0,
            },
            {
                "station": "Station A",
                "city": "Chennai",
                "pollutant": "pm25",
                "unit": "µg/m³",
                "timestamp": "2026-12-03T00:00:00Z",
                "value": 100.0,
            },
            {
                "station": "Station B",
                "city": "Chennai",
                "pollutant": "pm25",
                "unit": "µg/m³",
                "timestamp": "2026-12-02T12:00:00Z",
                "value": 30.0,
            },
            {
                "station": "Station A",
                "city": "Chennai",
                "pollutant": "pm10",
                "unit": "µg/m³",
                "timestamp": "2026-12-03T00:00:00Z",
                "value": 150.0,
            },
        ]
    )


def test_assesses_only_selected_pollutant_and_unit(observations):
    result = assess_environmental_impact(
        observations,
        pollutant="pm25",
        unit="µg/m³",
        threshold=60,
        window_days=30,
        minimum_observations=1,
    )

    assert result["summary"]["observations"] == 4
    assert set(result["stations"]["pollutant"]) == {"pm25"}
    assert set(result["stations"]["unit"]) == {"µg/m³"}


def test_calculates_recorded_exceedance_percentage(observations):
    result = assess_environmental_impact(
        observations,
        pollutant="pm25",
        unit="µg/m³",
        threshold=60,
        window_days=30,
        minimum_observations=1,
    )

    assert result["summary"]["exceedance_observations"] == 2
    assert result["summary"]["exceedance_percent"] == pytest.approx(50.0)


def test_station_screening_status(observations):
    result = assess_environmental_impact(
        observations,
        pollutant="pm25",
        unit="µg/m³",
        threshold=60,
        window_days=30,
        minimum_observations=1,
    )

    stations = result["stations"].set_index("station")

    assert (
        stations.loc["Station A", "screening_status"]
        == "Frequent recorded exceedances"
    )

    assert (
        stations.loc["Station B", "screening_status"]
        == "No recorded exceedances"
    )


def test_insufficient_observations_are_flagged(observations):
    result = assess_environmental_impact(
        observations,
        pollutant="pm25",
        unit="µg/m³",
        threshold=60,
        window_days=30,
        minimum_observations=3,
    )

    stations = result["stations"].set_index("station")

    assert (
        stations.loc["Station B", "screening_status"]
        == "Insufficient observations"
    )


def test_empty_matching_data_returns_empty_result(observations):
    result = assess_environmental_impact(
        observations,
        pollutant="no2",
        unit="µg/m³",
        threshold=40,
    )

    assert result["stations"].empty
    assert result["summary"] == {}
    assert result["as_of"] is None


def test_rejects_invalid_threshold(observations):
    with pytest.raises(ValueError):
        assess_environmental_impact(
            observations,
            pollutant="pm25",
            unit="µg/m³",
            threshold=0,
        )


def test_rejects_missing_columns():
    with pytest.raises(ValueError, match="Missing required columns"):
        assess_environmental_impact(
            pd.DataFrame({"station": ["A"]}),
            pollutant="pm25",
            unit="µg/m³",
            threshold=60,
        )


def test_rejects_invalid_window(observations):
    with pytest.raises(ValueError):
        assess_environmental_impact(
            observations,
            pollutant="pm25",
            unit="µg/m³",
            threshold=60,
            window_days=0,
        )
