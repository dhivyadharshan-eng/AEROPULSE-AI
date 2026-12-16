
import pandas as pd
import pytest

from modules.intelligent_recommendations import (
    build_intelligent_recommendations,
)


def test_spatial_hotspot_creates_recommendation():
    result = build_intelligent_recommendations(
        spatial=pd.DataFrame(
            [{
                "station": "Station A",
                "spatial_status": "Higher than nearby peers",
                "difference_from_peer_percent": 35.0,
                "nearby_station_count": 4,
            }]
        )
    )

    recommendations = result["recommendations"]
    assert len(recommendations) == 1
    assert recommendations.iloc[0]["category"] == "Spatial hotspot"
    assert recommendations.iloc[0]["priority"] == "Medium"


def test_large_spatial_difference_is_high_priority():
    result = build_intelligent_recommendations(
        spatial=pd.DataFrame(
            [{
                "station": "Station A",
                "difference_from_peer_percent": 45.0,
                "nearby_station_count": 3,
            }]
        )
    )

    assert result["high"] == 1


def test_increasing_pattern_creates_recommendation():
    result = build_intelligent_recommendations(
        patterns=pd.DataFrame(
            [{
                "station": "Station B",
                "trend": "Gradually increasing",
                "observations": 80,
            }]
        )
    )

    assert result["total"] == 1
    assert result["recommendations"].iloc[0]["category"] == (
        "Recurring pollution pattern"
    )


def test_recurring_peak_creates_recommendation():
    result = build_intelligent_recommendations(
        patterns=pd.DataFrame(
            [{
                "station": "Station C",
                "trend": "Stable",
                "recurring_peak_hour_utc": 8,
                "recurring_peak_share_percent": 55.0,
            }]
        )
    )

    assert result["total"] == 1
    assert result["recommendations"].iloc[0]["priority"] == "Medium"


def test_increasing_forecast_creates_recommendation():
    result = build_intelligent_recommendations(
        forecasts=pd.DataFrame(
            [{
                "sensor_id": "sensor-1",
                "forecast_vs_recent_baseline": "Higher than recent baseline",
                "historical_reliability": "Good",
                "predicted_value": 42.5,
                "unit": "µg/m³",
            }]
        )
    )

    assert result["total"] == 1
    assert result["recommendations"].iloc[0]["category"] == (
        "Forecast preparedness"
    )
    assert result["high"] == 1


def test_frequent_recorded_exceedances_create_high_priority():
    result = build_intelligent_recommendations(
        impact=pd.DataFrame(
            [{
                "station": "Station D",
                "screening_status": "Frequent recorded exceedances",
                "exceedance_percent": 40.0,
                "observation_count": 50,
                "threshold": 30.0,
                "unit": "µg/m³",
            }]
        )
    )

    assert result["high"] == 1
    assert result["recommendations"].iloc[0]["category"] == (
        "Recorded threshold exceedances"
    )


def test_insufficient_impact_data_creates_low_priority():
    result = build_intelligent_recommendations(
        impact=pd.DataFrame(
            [{
                "station": "Station E",
                "screening_status": "Insufficient observations",
            }]
        )
    )

    assert result["low"] == 1
    assert result["recommendations"].iloc[0]["category"] == (
        "Data coverage"
    )


def test_empty_inputs_return_data_availability_recommendation():
    result = build_intelligent_recommendations()

    assert result["total"] == 1
    assert result["recommendations"].iloc[0]["category"] == (
        "Data availability"
    )


def test_recommendations_are_sorted_by_priority():
    result = build_intelligent_recommendations(
        spatial=pd.DataFrame(
            [{
                "station": "Station Low",
                "difference_from_peer_percent": 25.0,
                "nearby_station_count": 2,
            }]
        ),
        impact=pd.DataFrame(
            [{
                "station": "Station High",
                "screening_status": "Frequent recorded exceedances",
                "exceedance_percent": 35.0,
                "observation_count": 20,
            }]
        ),
    )

    priorities = result["recommendations"]["priority"].tolist()
    assert priorities[0] == "High"
    assert priorities[-1] == "Medium"


def test_max_recommendations_must_be_positive():
    with pytest.raises(ValueError):
        build_intelligent_recommendations(max_recommendations=0)


def test_max_recommendations_limits_output():
    spatial = pd.DataFrame(
        [
            {
                "station": f"Station {index}",
                "difference_from_peer_percent": 25.0,
                "nearby_station_count": 2,
            }
            for index in range(5)
        ]
    )

    result = build_intelligent_recommendations(
        spatial=spatial,
        max_recommendations=2,
    )

    assert result["total"] == 2
