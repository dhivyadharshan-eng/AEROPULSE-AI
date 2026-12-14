import pandas as pd

from modules.pollution_intelligence import analyze_pollution_intelligence


def test_station_trend_and_relative_hotspot_are_explained():
    rows = []
    # Anchor dataset at day 13. Both stations have two days in both windows.
    for station, recent_values in [
        ("Station A", [100, 110, 105]),
        ("Station B", [30, 32, 31]),
    ]:
        for day, value in [(0, 20), (2, 22), (7, *recent_values[:1]),
                           (9, *recent_values[1:2]), (13, *recent_values[2:3])]:
            rows.append({
                "station": station,
                "timestamp": pd.Timestamp("2026-01-01", tz="UTC") + pd.Timedelta(days=day),
                "pollutant": "pm25",
                "value": value,
                "unit": "µg/m³",
            })
    result = analyze_pollution_intelligence(pd.DataFrame(rows))
    assert not result["stations"].empty
    assert "explanation" in result["stations"].columns
    assert "trend" in result["stations"].columns


def test_empty_input_returns_empty_result():
    result = analyze_pollution_intelligence(pd.DataFrame())
    assert result["stations"].empty
