
from pathlib import Path

import pandas as pd

from database.db import load_openaq_observations

from modules.data_validation import (
    validate_openaq_data
)


def clean_openaq_data():

    raw = load_openaq_observations()

    if raw.empty:
        return raw, {}

    valid, report = validate_openaq_data(raw)

    valid = valid.drop_duplicates(
        subset=[
            "sensor_id",
            "timestamp",
            "pollutant"
        ]
    )

    valid = valid.sort_values(
        ["sensor_id", "timestamp"]
    )

    valid["station"] = (
        valid["station"]
        .fillna("Unknown station")
        .astype(str)
    )

    valid["unit"] = (
        valid["unit"]
        .fillna("unknown")
        .astype(str)
    )

    report["cleaned_records"] = len(valid)

    report["removed_records"] = (
        len(raw) - len(valid)
    )

    return valid, report


def save_processed_data(
    df,
    path="data/processed/openaq_cleaned.csv"
):

    destination = Path(path)

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(
        destination,
        index=False
    )

    return str(destination)
