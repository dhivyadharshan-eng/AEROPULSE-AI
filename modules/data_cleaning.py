
"""Data cleaning and outlier detection for real OpenAQ observations."""

from pathlib import Path

import numpy as np
import pandas as pd

from database.db import load_openaq_observations
from modules.data_validation import validate_openaq_data


def flag_iqr_outliers(df, minimum_group_size=8, multiplier=1.5):
    """Flag potential outliers separately by pollutant and unit."""

    data = df.copy()

    data["is_potential_outlier"] = False
    data["outlier_reason"] = ""

    if data.empty or "value" not in data.columns:
        return data, 0

    if "unit" not in data.columns:
        data["unit"] = "unknown"

    data["unit"] = (
        data["unit"]
        .fillna("unknown")
        .astype(str)
    )

    grouping = ["pollutant", "unit"]

    for _, group in data.groupby(grouping, dropna=False):

        if len(group) < minimum_group_size:
            continue

        values = pd.to_numeric(
            group["value"],
            errors="coerce",
        ).dropna()

        if len(values) < minimum_group_size:
            continue

        q1 = values.quantile(0.25)
        q3 = values.quantile(0.75)
        iqr = q3 - q1

        lower_limit = q1 - multiplier * iqr
        upper_limit = q3 + multiplier * iqr

        outlier_indices = values[
            (values < lower_limit)
            | (values > upper_limit)
        ].index

        data.loc[
            outlier_indices,
            "is_potential_outlier",
        ] = True

        data.loc[
            outlier_indices,
            "outlier_reason",
        ] = "Outside IQR range for pollutant and unit"

    count = int(data["is_potential_outlier"].sum())

    return data, count


def clean_openaq_data():
    """
    Return a cleaned copy of real OpenAQ observations.

    Raw database records are never modified.
    """

    raw = load_openaq_observations()

    empty_report = {
        "total": 0,
        "valid": 0,
        "invalid": 0,
        "missing": 0,
        "duplicates": 0,
        "valid_percentage": 0.0,
        "issues": {},
        "cleaned_records": 0,
        "removed_records": 0,
        "potential_outliers": 0,
    }

    if raw.empty:
        return raw.copy(), empty_report

    valid, report = validate_openaq_data(raw)

    valid = valid.copy()

    if "station" not in valid.columns:
        valid["station"] = "Unknown station"
    else:
        valid["station"] = (
            valid["station"]
            .fillna("Unknown station")
            .astype(str)
        )

    if "unit" not in valid.columns:
        valid["unit"] = "unknown"
    else:
        valid["unit"] = (
            valid["unit"]
            .fillna("unknown")
            .astype(str)
        )

    valid = valid.sort_values(
        ["sensor_id", "timestamp", "pollutant"]
    ).reset_index(drop=True)

    valid, outlier_count = flag_iqr_outliers(valid)

    report["cleaned_records"] = len(valid)
    report["removed_records"] = len(raw) - len(valid)
    report["potential_outliers"] = outlier_count

    report["processing_notes"] = [
        "Only real OpenAQ observations are processed.",
        "Invalid records and duplicates are excluded from the processed copy.",
        "Potential outliers are flagged, not deleted.",
        "Outlier detection considers pollutant and measurement unit.",
        "Raw database observations remain unchanged.",
    ]

    return valid, report


def save_processed_data(
    df,
    path="data/processed/openaq_cleaned.csv",
):
    """Save a processed snapshot without changing the raw database."""

    destination = Path(path)
    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    df.to_csv(destination, index=False)

    return str(destination)
