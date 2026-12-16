
"""Phase 10 cross-phase integration and regression tests."""

import pandas as pd

from modules.intelligent_recommendations import (
    build_intelligent_recommendations,
)


def make_phase10_inputs():
    """Build controlled outputs matching the Phase 10 result contracts."""

    spatial = pd.DataFrame(
        [
            {
                "station": "Spatial Station",
                "spatial_status": "Higher than nearby peers",
                "difference_from_peer_percent": 45.0,
                "nearby_station_count": 4,
            }
        ]
    )

    patterns = pd.DataFrame(
        [
            {
                "station": "Pattern Station",
                "trend": "Gradually increasing",
                "recurring_peak_hour_utc": 8,
                "recurring_peak_share_percent": 60.0,
                "variability_cv_percent": 22.0,
                "observations": 120,
            }
        ]
    )

    forecasts = pd.DataFrame(
        [
            {
                "sensor_id": "forecast-sensor-01",
                "forecast_vs_recent_baseline": (
                    "Higher than recent baseline"
                ),
                "historical_reliability": "Good",
                "recent_change_percent": 18.0,
                "predicted_value": 48.5,
                "unit": "µg/m³",
            }
        ]
    )

    impact = pd.DataFrame(
        [
            {
                "station": "Impact Station",
                "screening_status": "Frequent recorded exceedances",
                "exceedance_percent": 35.0,
                "observation_count": 80,
                "threshold": 30.0,
                "mean_value": 38.2,
                "unit": "µg/m³",
            }
        ]
    )

    return spatial, patterns, forecasts, impact


def test_all_phase10_sources_generate_recommendations():
    spatial, patterns, forecasts, impact = make_phase10_inputs()

    result = build_intelligent_recommendations(
        spatial=spatial,
        patterns=patterns,
        forecasts=forecasts,
        impact=impact,
    )

    recommendations = result["recommendations"]

    categories = set(recommendations["category"])

    assert {
        "Spatial hotspot",
        "Recurring pollution pattern",
        "Forecast preparedness",
        "Recorded threshold exceedances",
    }.issubset(categories)

    assert result["total"] >= 4


def test_recommendations_preserve_source_phase():
    spatial, patterns, forecasts, impact = make_phase10_inputs()

    result = build_intelligent_recommendations(
        spatial=spatial,
        patterns=patterns,
        forecasts=forecasts,
        impact=impact,
    )

    sources = set(result["recommendations"]["source_phase"])

    assert "Phase 10A — Spatial Intelligence" in sources
    assert "Phase 10B — Pollution Pattern Analysis" in sources
    assert "Phase 10C — Advanced Forecast Insights" in sources
    assert "Phase 10D — Environmental Impact Assessment" in sources


def test_every_recommendation_has_explanation_and_evidence():
    spatial, patterns, forecasts, impact = make_phase10_inputs()

    result = build_intelligent_recommendations(
        spatial=spatial,
        patterns=patterns,
        forecasts=forecasts,
        impact=impact,
    )

    recommendations = result["recommendations"]

    for column in (
        "priority",
        "category",
        "station",
        "recommended_action",
        "reason",
        "supporting_evidence",
        "source_phase",
    ):
        assert column in recommendations.columns
        assert recommendations[column].notna().all()
        assert recommendations[column].astype(str).str.strip().ne("").all()


def test_priority_counts_match_recommendation_rows():
    spatial, patterns, forecasts, impact = make_phase10_inputs()

    result = build_intelligent_recommendations(
        spatial=spatial,
        patterns=patterns,
        forecasts=forecasts,
        impact=impact,
    )

    recommendations = result["recommendations"]

    assert result["total"] == len(recommendations)
    assert result["high"] == int(
        recommendations["priority"].eq("High").sum()
    )
    assert result["medium"] == int(
        recommendations["priority"].eq("Medium").sum()
    )
    assert result["low"] == int(
        recommendations["priority"].eq("Low").sum()
    )


def test_recommendations_are_sorted_high_to_low():
    spatial, patterns, forecasts, impact = make_phase10_inputs()

    # Reduce the spatial finding to a Medium-priority trigger.
    spatial.loc[0, "difference_from_peer_percent"] = 25.0

    result = build_intelligent_recommendations(
        spatial=spatial,
        patterns=pd.DataFrame(),
        forecasts=pd.DataFrame(),
        impact=impact,
    )

    priorities = result["recommendations"]["priority"].tolist()

    order = {"High": 0, "Medium": 1, "Low": 2}
    numeric_order = [order[value] for value in priorities]

    assert numeric_order == sorted(numeric_order)


def test_source_dataframes_are_not_modified():
    spatial, patterns, forecasts, impact = make_phase10_inputs()

    original_frames = [
        frame.copy(deep=True)
        for frame in (spatial, patterns, forecasts, impact)
    ]

    build_intelligent_recommendations(
        spatial=spatial,
        patterns=patterns,
        forecasts=forecasts,
        impact=impact,
    )

    for actual, expected in zip(
        (spatial, patterns, forecasts, impact),
        original_frames,
    ):
        pd.testing.assert_frame_equal(actual, expected)


def test_identical_inputs_produce_identical_recommendations():
    spatial, patterns, forecasts, impact = make_phase10_inputs()

    first = build_intelligent_recommendations(
        spatial=spatial,
        patterns=patterns,
        forecasts=forecasts,
        impact=impact,
    )

    second = build_intelligent_recommendations(
        spatial=spatial,
        patterns=patterns,
        forecasts=forecasts,
        impact=impact,
    )

    pd.testing.assert_frame_equal(
        first["recommendations"],
        second["recommendations"],
    )


def test_missing_optional_phase_results_are_supported():
    result = build_intelligent_recommendations(
        spatial=pd.DataFrame(
            [
                {
                    "station": "Only Spatial Station",
                    "difference_from_peer_percent": 30.0,
                    "nearby_station_count": 3,
                }
            ]
        )
    )

    assert result["total"] == 1
    assert result["recommendations"].iloc[0]["category"] == (
        "Spatial hotspot"
    )


def test_empty_upstream_results_return_data_availability_notice():
    result = build_intelligent_recommendations(
        spatial=pd.DataFrame(),
        patterns=pd.DataFrame(),
        forecasts=pd.DataFrame(),
        impact=pd.DataFrame(),
    )

    assert result["total"] == 1
    assert result["recommendations"].iloc[0]["category"] == (
        "Data availability"
    )


def test_recommendation_limit_is_respected_across_phases():
    spatial, patterns, forecasts, impact = make_phase10_inputs()

    result = build_intelligent_recommendations(
        spatial=spatial,
        patterns=patterns,
        forecasts=forecasts,
        impact=impact,
        max_recommendations=2,
    )

    assert result["total"] == 2
    assert len(result["recommendations"]) == 2


def test_forecast_without_increasing_direction_does_not_trigger_action():
    forecasts = pd.DataFrame(
        [
            {
                "sensor_id": "forecast-sensor-02",
                "forecast_vs_recent_baseline": (
                    "Lower than recent baseline"
                ),
                "historical_reliability": "Good",
                "predicted_value": 20.0,
                "unit": "µg/m³",
            }
        ]
    )

    result = build_intelligent_recommendations(
        forecasts=forecasts,
    )

    assert not result["recommendations"]["category"].eq(
        "Forecast preparedness"
    ).any()
