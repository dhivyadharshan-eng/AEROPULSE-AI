
"""Validation helpers for environmental observations.

Validation works on copies of the data. It never modifies raw database
records or mixes different data sources.
"""

import numpy as np
import pandas as pd


REQUIRED_OPENAQ_COLUMNS = [
    "sensor_id",
    "location_id",
    "timestamp",
    "pollutant",
    "value",
]


def validate_openaq_data(df):
    """Validate real OpenAQ observations and return a quality report."""

    if df is None or df.empty:
        return (
            pd.DataFrame() if df is None else df.copy(),
            {
                "total": 0,
                "valid": 0,
                "invalid": 0,
                "missing": 0,
                "duplicates": 0,
                "valid_percentage": 0.0,
                "issues": {},
            },
        )

    # Check required columns
    missing_columns = [
        column
        for column in REQUIRED_OPENAQ_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    data = df.copy()
    total = len(data)

    # Convert values into consistent data types
    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce",
    )

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        errors="coerce",
        utc=True,
    )

    data["pollutant"] = (
        data["pollutant"]
        .astype("string")
        .str.lower()
        .str.strip()
    )

    # Individual validation checks
    issues = {
        "missing_sensor_id": data["sensor_id"].isna(),

        "missing_location_id": data["location_id"].isna(),

        "missing_timestamp": data["timestamp"].isna(),

        "missing_pollutant": (
            data["pollutant"].isna()
            | data["pollutant"].eq("")
        ),

        "missing_or_invalid_value": data["value"].isna(),

        "negative_value": (
            data["value"].notna()
            & (data["value"] < 0)
        ),

        "non_finite_value": (
            data["value"].notna()
            & ~np.isfinite(data["value"])
        ),
    }

    # Detect duplicate sensor observations
    duplicate_mask = data.duplicated(
        subset=[
            "sensor_id",
            "timestamp",
            "pollutant",
        ],
        keep="first",
    )

    issues["duplicate_observation"] = duplicate_mask

    # Combine all validation failures
    invalid_mask = pd.Series(
        False,
        index=data.index,
        dtype=bool,
    )

    for mask in issues.values():
        invalid_mask |= mask.fillna(False).astype(bool)

    valid_data = data.loc[~invalid_mask].copy()

    # Count each issue separately
    issue_counts = {
        name: int(mask.fillna(False).sum())
        for name, mask in issues.items()
    }

    valid_count = len(valid_data)
    invalid_count = total - valid_count

    missing_count = int(
        data[REQUIRED_OPENAQ_COLUMNS]
        .isna()
        .sum()
        .sum()
    )

    report = {
        "total": total,
        "valid": valid_count,
        "invalid": invalid_count,
        "missing": missing_count,
        "duplicates": issue_counts[
            "duplicate_observation"
        ],
        "valid_percentage": round(
            valid_count / total * 100,
            2,
        ) if total else 0.0,
        "issues": issue_counts,
        "notes": [
            "Issue counts can overlap.",
            "Positive extreme values are not automatically rejected.",
            "Pollutant units must be considered during outlier analysis.",
            "Raw database records are never modified.",
        ],
    }

    return valid_data, report


def validate_historical_data(df):
    """Validate historical CSV data separately from OpenAQ data."""

    if df is None or df.empty:
        return (
            pd.DataFrame() if df is None else df.copy(),
            {
                "total": 0,
                "valid": 0,
                "invalid": 0,
            },
        )

    data = df.copy()

    if "timestamp" not in data.columns:
        raise ValueError(
            "Historical data requires a timestamp column."
        )

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        errors="coerce",
        utc=True,
    )

    invalid_mask = data["timestamp"].isna()

    for column in ["pm25", "pm10"]:

        if column not in data.columns:
            continue

        data[column] = pd.to_numeric(
            data[column],
            errors="coerce",
        )

        invalid_mask |= (
            data[column].isna()
            | (data[column] < 0)
            | (
                data[column].notna()
                & ~np.isfinite(data[column])
            )
        )

    valid_data = data.loc[~invalid_mask].copy()

    return valid_data, {
        "total": len(data),
        "valid": len(valid_data),
        "invalid": int(invalid_mask.sum()),
    }
