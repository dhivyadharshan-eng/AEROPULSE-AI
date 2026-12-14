import pandas as pd
import pytest

from modules.spatial_intelligence import analyze_spatial_intelligence


def sample_observations():
    rows = []
    base = pd.Timestamp("2026-12-15T00:00:00Z")
    for station, lat, lon, values in [
        ("Central", 13.0827, 80.2707, [100, 110]),
        ("North", 13.1000, 80.2700, [50, 55]),
        ("Far", 13.5000, 80.8000, [200, 210]),
    ]:
        for day, value in enumerate(values):
            rows.append({
                "station": station,
                "city": "Chennai",
                "location_id": len(station),
                "timestamp": base - pd.Timedelta(days=day),
                "pollutant": "pm25",
                "value": value,
                "unit": "µg/m³",
                "latitude": lat,
                "longitude": lon,
            })
    return pd.DataFrame(rows)


def test_nearby_comparison_only_uses_same_pollutant_and_unit():
    result = analyze_spatial_intelligence(
        sample_observations(), pollutant="pm25", unit="µg/m³", radius_km=10
    )
    stations = result["stations"].set_index("station")
    assert stations.loc["Central", "nearby_station_count"] == 1
    assert stations.loc["North", "nearby_station_count"] == 1
    assert stations.loc["Far", "nearby_station_count"] == 0
    assert stations.loc["Central", "spatial_status"] == "Higher than nearby peers"


def test_invalid_coordinates_are_excluded_but_counted():
    data = sample_observations()
    data.loc[0, "latitude"] = 999
    result = analyze_spatial_intelligence(data, pollutant="pm25", unit="µg/m³")
    assert result["excluded_without_coordinates"] == 1
    assert not result["stations"].empty


def test_empty_input_returns_clear_result():
    result = analyze_spatial_intelligence(pd.DataFrame())
    assert result["stations"].empty
    assert result["as_of"] is None


def test_missing_required_columns_raise_actionable_error():
    with pytest.raises(ValueError, match="missing required columns"):
        analyze_spatial_intelligence(pd.DataFrame({"station": ["A"]}))


def test_radius_is_validated():
    with pytest.raises(ValueError, match="radius_km"):
        analyze_spatial_intelligence(sample_observations(), radius_km=0)
