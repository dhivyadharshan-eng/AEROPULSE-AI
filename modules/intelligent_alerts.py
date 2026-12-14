"""Phase 8D: evidence-based alert generation (no database writes)."""
from __future__ import annotations
import pandas as pd


def build_intelligent_alerts(patterns: pd.DataFrame) -> pd.DataFrame:
    """Create explainable alerts from temporal anomaly classifications."""
    columns = [
        "location", "sensor_id", "pollutant", "measured_value", "unit",
        "severity", "pattern", "reason", "comparison", "recommended_action",
        "observation_time", "source",
    ]
    if patterns is None or patterns.empty:
        return pd.DataFrame(columns=columns)
    required = {
        "sensor_id", "station", "pollutant", "value", "unit",
        "timestamp", "anomaly_candidate", "persistent_elevation",
        "explanation", "baseline_median", "robust_z",
    }
    missing = required - set(patterns.columns)
    if missing:
        raise ValueError(f"Alert input missing columns: {sorted(missing)}")
    data = patterns[patterns["anomaly_candidate"].fillna(False)].copy()
    if data.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    for _, row in data.iterrows():
        persistent = bool(row["persistent_elevation"])
        z = float(row["robust_z"]) if pd.notna(row["robust_z"]) else 0.0
        severity = "High" if persistent and z >= 5 else "Medium" if persistent or z >= 5 else "Review"
        action = (
            "Compare the next observations and nearby stations; escalate monitoring if the elevation continues."
            if persistent else
            "Verify the sensor and compare the next available reading before treating this as a sustained pollution event."
        )
        rows.append({
            "location": str(row["station"]),
            "sensor_id": row["sensor_id"],
            "pollutant": str(row["pollutant"]).upper(),
            "measured_value": float(row["value"]),
            "unit": str(row["unit"]),
            "severity": severity,
            "pattern": str(row["pattern"]),
            "reason": str(row["explanation"]),
            "comparison": (
                f"Prior median {float(row['baseline_median']):.2f} {row['unit']}; "
                f"robust z-score {z:.2f}"
            ),
            "recommended_action": action,
            "observation_time": row["timestamp"],
            "source": str(row.get("source", "OpenAQ observations")),
        })
    result = pd.DataFrame(rows, columns=columns)
    return result.sort_values(
        ["severity", "observation_time"],
        ascending=[True, False],
    ).reset_index(drop=True)
