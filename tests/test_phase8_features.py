import numpy as np
import pandas as pd

from modules.anomaly_intelligence import analyze_anomaly_patterns
from modules.intelligent_alerts import build_intelligent_alerts
from modules.decision_support import build_decision_support
from modules.forecasting import forecast_station


def sample_observations(n=100):
    dates = pd.date_range("2026-01-01", periods=n, freq="D", tz="UTC")
    values = [20 + (i % 5) for i in range(n)]
    values[-3:] = [80, 85, 90]
    return pd.DataFrame({
        "sensor_id": [1] * n,
        "station": ["Station A"] * n,
        "pollutant": ["pm25"] * n,
        "unit": ["µg/m³"] * n,
        "timestamp": dates,
        "value": values,
        "source": ["OpenAQ"] * n,
    })


def test_anomaly_intelligence_uses_previous_history_and_flags_persistence():
    result = analyze_anomaly_patterns(sample_observations())
    candidates = result[result["anomaly_candidate"]]
    assert not candidates.empty
    assert candidates["persistent_elevation"].any()
    assert candidates["explanation"].str.contains("prior median").all()


def test_alerts_include_reason_comparison_and_action():
    patterns = analyze_anomaly_patterns(sample_observations())
    alerts = build_intelligent_alerts(patterns)
    assert not alerts.empty
    assert {"severity", "reason", "comparison", "recommended_action"} <= set(alerts.columns)


def test_decision_support_is_evidence_linked():
    hotspots = pd.DataFrame([{
        "station": "Station A", "trend": "Increasing",
        "relative_hotspot": True, "explanation": "Mean increased 20 percent."
    }])
    result = build_decision_support(hotspots, pd.DataFrame(), "Institutions")
    assert "Mean increased 20 percent." in result.iloc[0]["evidence"]
    assert "nearby stations" in result.iloc[0]["recommendation"]


def test_daily_forecast_has_holdout_and_future_dates():
    data = sample_observations(120)
    result = forecast_station(data, horizon=5, minimum_days=45)
    assert not result["forecasts"].empty
    assert not result["evaluation"].empty
    assert not result["validation"].empty
    assert len(result["forecasts"]) == 5
    assert (result["forecasts"]["lower_90"] <= result["forecasts"]["predicted_value"]).all()
