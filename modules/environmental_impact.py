
"""AEROPULSE AI — Phase 10D Environmental Impact Assessment.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {
    "station",
    "pollutant",
    "unit",
    "timestamp",
    "value",
}


def assess_environmental_impact(
    observations: pd.DataFrame,
    *,
    pollutant: str,
    unit: str,
    threshold: float,
    window_days: int = 30,
    minimum_observations: int = 3,
) -> dict:
    """Summarize observed concentrations against a user-selected threshold.

    The analysis window is anchored to the latest valid observation for the
    selected pollutant and unit. Exceedance percentages are based on recorded
    observations, not inferred continuous exposure duration.
    """

    if not isinstance(observations, pd.DataFrame):
        raise TypeError("observations must be a pandas DataFrame")

    missing = REQUIRED_COLUMNS - set(observations.columns)
    if missing:
        raise ValueError(
            "Missing required columns: " + ", ".join(sorted(missing))
        )

    if not pollutant or not str(pollutant).strip():
        raise ValueError("pollutant must be provided")

    if not unit or not str(unit).strip():
        raise ValueError("unit must be provided")

    try:
        threshold = float(threshold)
    except (TypeError, ValueError) as exc:
        raise ValueError("threshold must be a positive number") from exc

    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("threshold must be a finite positive number")

    if isinstance(window_days, bool) or int(window_days) != window_days:
        raise ValueError("window_days must be an integer")

    if not 1 <= int(window_days) <= 365:
        raise ValueError("window_days must be between 1 and 365")

    if (
        isinstance(minimum_observations, bool)
        or int(minimum_observations) != minimum_observations
        or int(minimum_observations) < 1
    ):
        raise ValueError("minimum_observations must be a positive integer")

    data = observations.copy()

    data["pollutant"] = (
        data["pollutant"].astype("string").str.strip().str.lower()
    )
    data["unit"] = data["unit"].astype("string").str.strip()
    data["timestamp"] = pd.to_datetime(
        data["timestamp"], utc=True, errors="coerce"
    )
    data["value"] = pd.to_numeric(data["value"], errors="coerce")

    data = data[
        data["pollutant"].eq(str(pollutant).strip().lower())
        & data["unit"].eq(str(unit).strip())
    ].copy()

    data = data.dropna(subset=["timestamp", "value", "station"])
    data = data[np.isfinite(data["value"]) & (data["value"] >= 0)]

    if data.empty:
        return {
            "stations": pd.DataFrame(),
            "summary": {},
            "as_of": None,
            "window_start": None,
            "message": (
                "No valid observations are available for this pollutant "
                "and measurement unit."
            ),
        }

    as_of = data["timestamp"].max()
    window_start = as_of - pd.Timedelta(days=int(window_days))
    data = data[
        data["timestamp"].between(window_start, as_of, inclusive="both")
    ].copy()

    if data.empty:
        return {
            "stations": pd.DataFrame(),
            "summary": {},
            "as_of": as_of,
            "window_start": window_start,
            "message": "No observations fall inside the selected analysis window.",
        }

    data["is_above_threshold"] = data["value"] > threshold
    data["observation_date"] = data["timestamp"].dt.floor("D")

    # Use station and city as descriptive grouping fields when available.
    group_columns = ["station"]
    if "city" in data.columns:
        data["city"] = data["city"].fillna("Not reported").astype(str)
        group_columns.append("city")

    grouped = data.groupby(group_columns, dropna=False, sort=True)

    stations = grouped.agg(
        observations=("value", "size"),
        mean_concentration=("value", "mean"),
        median_concentration=("value", "median"),
        maximum_concentration=("value", "max"),
        p95_concentration=("value", lambda values: values.quantile(0.95)),
        exceedance_observations=("is_above_threshold", "sum"),
        observed_days=("observation_date", "nunique"),
        latest_observation=("timestamp", "max"),
    ).reset_index()

    exceedance_days = (
        data[data["is_above_threshold"]]
        .groupby(group_columns)["observation_date"]
        .nunique()
        .rename("exceedance_days")
        .reset_index()
    )

    stations = stations.merge(
        exceedance_days,
        on=group_columns,
        how="left",
    )

    stations["exceedance_days"] = (
        stations["exceedance_days"].fillna(0).astype(int)
    )

    stations["exceedance_percent"] = (
        stations["exceedance_observations"]
        .div(stations["observations"])
        .mul(100)
    )

    stations["observation_coverage_percent"] = (
        stations["observed_days"].div(int(window_days)).mul(100).clip(upper=100)
    )

    stations["data_age_days"] = (
        as_of - stations["latest_observation"]
    ).dt.total_seconds().div(86400).clip(lower=0)

    stations["threshold"] = threshold
    stations["unit"] = str(unit).strip()
    stations["pollutant"] = str(pollutant).strip().lower()

    def classify(row: pd.Series) -> str:
        if row["observations"] < int(minimum_observations):
            return "Insufficient observations"
        if row["exceedance_observations"] == 0:
            return "No recorded exceedances"
        if row["exceedance_percent"] >= 25:
            return "Frequent recorded exceedances"
        return "Occasional recorded exceedances"

    stations["screening_status"] = stations.apply(classify, axis=1)

    stations["assessment_note"] = stations["screening_status"].map(
        {
            "Insufficient observations": (
                "Too few valid observations for the selected minimum."
            ),
            "No recorded exceedances": (
                "No recorded value was above the selected screening threshold."
            ),
            "Occasional recorded exceedances": (
                "Some recorded values were above the selected threshold."
            ),
            "Frequent recorded exceedances": (
                "At least 25% of recorded values were above the selected threshold."
            ),
        }
    )

    stations = stations.sort_values(
        ["exceedance_percent", "mean_concentration"],
        ascending=[False, False],
    ).reset_index(drop=True)

    total_observations = int(len(data))
    total_exceedances = int(data["is_above_threshold"].sum())

    summary = {
        "stations_assessed": int(stations["station"].nunique()),
        "observations": total_observations,
        "mean_concentration": float(data["value"].mean()),
        "maximum_concentration": float(data["value"].max()),
        "exceedance_observations": total_exceedances,
        "exceedance_percent": (
            total_exceedances / total_observations * 100
        ),
        "stations_with_exceedances": int(
            stations.loc[
                stations["exceedance_observations"] > 0, "station"
            ].nunique()
        ),
        "threshold": threshold,
        "unit": str(unit).strip(),
        "pollutant": str(pollutant).strip().lower(),
        "window_days": int(window_days),
    }

    return {
        "stations": stations,
        "summary": summary,
        "as_of": as_of,
        "window_start": window_start,
        "message": (
            f"Assessed {total_observations:,} valid observations across "
            f"{summary['stations_assessed']:,} stations."
        ),
    }
