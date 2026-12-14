"""Phase 8C: temporal anomaly interpretation for real observations."""
from __future__ import annotations
import numpy as np
import pandas as pd

from modules.cache_utils import cache_data


@cache_data(ttl=300, max_entries=12, show_spinner=False)
def analyze_anomaly_patterns(
    observations: pd.DataFrame,
    history_size: int = 12,
    min_history: int = 6,
    robust_z_threshold: float = 3.5,
    increase_percent_threshold: float = 50.0,
) -> pd.DataFrame:
    """Use prior readings only; classify isolated spikes vs repeated elevation."""
    if observations is None or observations.empty:
        return pd.DataFrame()
    required = {"sensor_id", "pollutant", "timestamp", "value"}
    missing = required - set(observations.columns)
    if missing:
        raise ValueError(f"Missing anomaly columns: {sorted(missing)}")
    data = observations.copy().reset_index(drop=True)
    data["timestamp"] = pd.to_datetime(data["timestamp"], errors="coerce", utc=True)
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    if "unit" not in data:
        data["unit"] = "unknown"
    if "station" not in data:
        data["station"] = data["sensor_id"].astype(str)
    data = data.replace([np.inf, -np.inf], np.nan).dropna(
        subset=["sensor_id", "pollutant", "timestamp", "value"]
    )
    data = data[data["value"] >= 0].copy()
    data["baseline_median"] = np.nan
    data["robust_z"] = np.nan
    data["increase_percent"] = np.nan
    data["anomaly_candidate"] = False
    data["persistent_elevation"] = False
    data["pattern"] = "Insufficient baseline"
    data["explanation"] = ""

    keys = ["sensor_id", "pollutant", "unit"]
    for _, group in data.groupby(keys, dropna=False, sort=False):
        ordered = group.sort_values("timestamp")
        vals = ordered["value"].astype(float).to_numpy()
        indexes = ordered.index.to_list()
        candidate_positions = []
        for i, idx in enumerate(indexes):
            history = vals[max(0, i-history_size):i]
            if len(history) < min_history:
                continue
            median = float(np.median(history))
            mad = float(np.median(np.abs(history - median)))
            if mad > 0:
                scale = 1.4826 * mad
            else:
                q1, q3 = np.percentile(history, [25, 75])
                scale = float((q3-q1)/1.349)
            difference = vals[i] - median
            z = difference / scale if scale > 0 else (999.0 if difference > 0 else 0.0)
            pct = (difference / abs(median) * 100.0) if median > 0 else np.nan
            candidate = difference > 0 and z >= robust_z_threshold and (
                (pd.notna(pct) and pct >= increase_percent_threshold)
                or median == 0
            )
            data.loc[idx, ["baseline_median", "robust_z", "increase_percent", "anomaly_candidate"]] = [
                median, z, pct, bool(candidate)
            ]
            if candidate:
                candidate_positions.append((i, idx))
        # Persistent means >= 2 candidate observations in the most recent 5 available readings.
        for i, idx in candidate_positions:
            recent_candidates = [pos for pos, _ in candidate_positions if i-4 <= pos <= i]
            persistent = len(recent_candidates) >= 2
            data.loc[idx, "persistent_elevation"] = persistent
            data.loc[idx, "pattern"] = "Persistent elevation" if persistent else "Isolated spike"
            row = data.loc[idx]
            pct_text = f"{row['increase_percent']:.1f}% above" if pd.notna(row["increase_percent"]) else "above"
            data.loc[idx, "explanation"] = (
                f"Reading {row['value']:.2f} {row['unit']} is {pct_text} its prior "
                f"median baseline ({row['baseline_median']:.2f}); robust z-score "
                f"{row['robust_z']:.2f}. "
                + ("At least two elevated readings occurred in the recent five-reading window."
                   if persistent else "Only one qualifying reading appears in the recent five-reading window; verify before treating it as a sustained event.")
            )
    return data.sort_values("timestamp").reset_index(drop=True)
