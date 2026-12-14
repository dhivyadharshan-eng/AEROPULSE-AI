"""Phase 10A: coordinate-aware spatial comparison of real OpenAQ readings.

This module is read-only. It never combines historical uploads or simulated
IoT readings with the dedicated OpenAQ observations table.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from modules.cache_utils import cache_data


REQUIRED_COLUMNS = {"station", "timestamp", "pollutant", "value", "latitude", "longitude"}
EARTH_RADIUS_KM = 6371.0088


def _empty_result(message: str) -> dict:
    return {
        "stations": pd.DataFrame(),
        "as_of": None,
        "message": message,
        "excluded_without_coordinates": 0,
    }


def _haversine_matrix(latitude: np.ndarray, longitude: np.ndarray) -> np.ndarray:
    """Return pairwise great-circle distances in kilometres."""
    lat = np.radians(latitude)
    lon = np.radians(longitude)
    dlat = lat[:, None] - lat[None, :]
    dlon = lon[:, None] - lon[None, :]
    a = (
        np.sin(dlat / 2.0) ** 2
        + np.cos(lat[:, None]) * np.cos(lat[None, :]) * np.sin(dlon / 2.0) ** 2
    )
    return 2.0 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


@cache_data(ttl=300, max_entries=12, show_spinner=False)
def analyze_spatial_intelligence(
    observations: pd.DataFrame,
    pollutant: str | None = None,
    unit: str | None = None,
    radius_km: float = 25.0,
    window_days: int = 7,
    minimum_observations: int = 1,
) -> dict:
    """Compare station means with geographically nearby, unit-matched peers.

    The time window is anchored to the latest timestamp in the supplied data,
    making results deterministic and useful for delayed OpenAQ ingestion.
    Peer comparisons require the same pollutant and measurement unit.
    """
    if observations is None or observations.empty:
        return _empty_result("No real OpenAQ observations are available.")
    missing = REQUIRED_COLUMNS - set(observations.columns)
    if missing:
        raise ValueError("OpenAQ observations are missing required columns: " + ", ".join(sorted(missing)))
    if not 1 <= int(window_days) <= 90:
        raise ValueError("window_days must be between 1 and 90.")
    if not 1 <= int(minimum_observations) <= 10000:
        raise ValueError("minimum_observations must be between 1 and 10000.")
    if not np.isfinite(radius_km) or not 1 <= float(radius_km) <= 200:
        raise ValueError("radius_km must be between 1 and 200.")

    data = observations.copy()
    data["timestamp"] = pd.to_datetime(data["timestamp"], errors="coerce", utc=True)
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    data["latitude"] = pd.to_numeric(data["latitude"], errors="coerce")
    data["longitude"] = pd.to_numeric(data["longitude"], errors="coerce")
    data["pollutant"] = data["pollutant"].astype("string").str.strip().str.lower()
    data["station"] = data["station"].astype("string").str.strip()
    if "unit" not in data:
        data["unit"] = "unit not reported"
    data["unit"] = data["unit"].fillna("unit not reported").astype(str).str.strip()
    if "city" not in data:
        data["city"] = "Not reported"
    data["city"] = data["city"].fillna("Not reported").astype(str)
    if "location_id" not in data:
        data["location_id"] = pd.NA

    valid = data.dropna(subset=["timestamp", "value", "pollutant", "station"]).copy()
    valid = valid[np.isfinite(valid["value"])]
    valid = valid[valid["pollutant"].ne("") & valid["station"].ne("")]
    coordinate_mask = (
        valid["latitude"].between(-90, 90)
        & valid["longitude"].between(-180, 180)
    )
    excluded = int((~coordinate_mask).sum())
    valid = valid[coordinate_mask].copy()
    if valid.empty:
        result = _empty_result("No observations with valid station coordinates are available.")
        result["excluded_without_coordinates"] = excluded
        return result

    as_of = valid["timestamp"].max()
    start = as_of - pd.Timedelta(days=int(window_days) - 1)
    valid = valid[valid["timestamp"].between(start, as_of)].copy()
    if pollutant is not None:
        valid = valid[valid["pollutant"].eq(str(pollutant).lower())]
    if unit is not None:
        valid = valid[valid["unit"].eq(str(unit))]
    if valid.empty:
        result = _empty_result("No coordinate-valid observations match the selected pollutant, unit, and time window.")
        result["as_of"] = as_of
        result["excluded_without_coordinates"] = excluded
        return result

    # location_id distinguishes identically named OpenAQ locations where present.
    valid["location_key"] = valid["location_id"].astype("string").fillna(valid["station"])
    keys = ["location_key", "station", "city", "pollutant", "unit"]
    stations = (
        valid.groupby(keys, dropna=False)
        .agg(
            mean_value=("value", "mean"),
            median_value=("value", "median"),
            max_value=("value", "max"),
            observations=("value", "size"),
            latitude=("latitude", "mean"),
            longitude=("longitude", "mean"),
            latest_observation=("timestamp", "max"),
            active_days=("timestamp", lambda s: int(s.dt.floor("D").nunique())),
        )
        .reset_index()
    )
    stations = stations[stations["observations"] >= int(minimum_observations)].copy()
    if stations.empty:
        result = _empty_result("No stations meet the minimum observation requirement.")
        result["as_of"] = as_of
        result["excluded_without_coordinates"] = excluded
        return result

    stations["nearby_station_count"] = 0
    stations["nearest_peer_km"] = np.nan
    stations["nearby_peer_mean"] = np.nan
    stations["difference_from_peer_percent"] = np.nan
    stations["spatial_status"] = "Insufficient nearby peers"
    stations["peer_percentile"] = np.nan

    # Distances are only compared within the same pollutant AND unit.
    for _, index in stations.groupby(["pollutant", "unit"], dropna=False).groups.items():
        positions = np.asarray(list(index), dtype=int)
        subset = stations.loc[positions]
        if len(subset) < 2:
            continue
        distances = _haversine_matrix(
            subset["latitude"].to_numpy(dtype=float),
            subset["longitude"].to_numpy(dtype=float),
        )
        values = subset["mean_value"].to_numpy(dtype=float)
        for local_i, global_i in enumerate(positions):
            peers = (distances[local_i] <= float(radius_km))
            peers[local_i] = False
            peer_positions = np.flatnonzero(peers)
            if peer_positions.size == 0:
                continue
            peer_mean = float(np.mean(values[peer_positions]))
            own_value = float(values[local_i])
            nearby_count = int(peer_positions.size)
            nearest = float(np.min(distances[local_i, peer_positions]))
            difference = ((own_value - peer_mean) / abs(peer_mean) * 100.0) if peer_mean != 0 else np.nan
            stations.at[global_i, "nearby_station_count"] = nearby_count
            stations.at[global_i, "nearest_peer_km"] = nearest
            stations.at[global_i, "nearby_peer_mean"] = peer_mean
            stations.at[global_i, "difference_from_peer_percent"] = difference
            stations.at[global_i, "spatial_status"] = (
                "Higher than nearby peers" if np.isfinite(difference) and difference >= 20
                else "Lower than nearby peers" if np.isfinite(difference) and difference <= -20
                else "Similar to nearby peers"
            )
        comparable = subset["mean_value"].rank(method="average", pct=True) * 100.0
        stations.loc[positions, "peer_percentile"] = comparable.to_numpy()

    stations = stations.sort_values(
        ["nearby_station_count", "difference_from_peer_percent", "mean_value"],
        ascending=[False, False, False], na_position="last",
    ).reset_index(drop=True)
    return {
        "stations": stations,
        "as_of": as_of,
        "window_start": start,
        "window_days": int(window_days),
        "radius_km": float(radius_km),
        "message": "Spatial comparisons use real OpenAQ observations and only compare matching pollutant units.",
        "excluded_without_coordinates": excluded,
    }
