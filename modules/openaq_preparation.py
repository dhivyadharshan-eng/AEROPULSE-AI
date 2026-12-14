
"""Phase 4A: Prepare real OpenAQ observations for machine learning.

Raw SQLite observations are read-only here. All cleaning and aggregation
happen on copies returned by the storage layer.
"""

import numpy as np
import pandas as pd

from modules.cache_utils import cache_data
from modules.openaq_storage import load_observations


REQUIRED_COLUMNS = [
    "sensor_id",
    "pollutant",
    "timestamp",
    "value",
]

DUPLICATE_KEY = ["sensor_id", "pollutant", "timestamp"]


@cache_data(ttl=60, show_spinner=False)
def load_raw_openaq():
    """Load only records stored in the dedicated OpenAQ table."""
    frame = load_observations()

    if frame.empty:
        return frame

    frame = frame.copy()

    if "source" in frame.columns:
        source = frame["source"].fillna("").astype(str)
        frame = frame[source.str.contains("OpenAQ", case=False)].copy()

    return frame


def inspect_openaq_data(raw):
    """Return database-quality metrics without modifying raw observations."""
    if raw.empty:
        return {
            "total_records": 0,
            "date_min": None,
            "date_max": None,
            "pollutants": 0,
            "sensors": 0,
            "stations": 0,
            "duplicate_records": 0,
            "invalid_timestamps": 0,
            "invalid_values": 0,
            "negative_values": 0,
            "future_timestamps": 0,
            "missing": pd.DataFrame(),
            "pollutant_summary": pd.DataFrame(),
        }

    data = raw.copy()

    for column in REQUIRED_COLUMNS:
        if column not in data.columns:
            data[column] = np.nan

    parsed_time = pd.to_datetime(
        data["timestamp"], errors="coerce", utc=True
    )
    numeric_value = pd.to_numeric(data["value"], errors="coerce")

    missing_columns = [
        "location_id", "sensor_id", "station", "city",
        "pollutant", "timestamp", "value", "unit",
        "latitude", "longitude", "source", "fetched_at",
    ]

    missing_rows = []
    for column in missing_columns:
        if column in data.columns:
            missing_rows.append({
                "column": column,
                "missing_count": int(data[column].isna().sum()),
                "missing_percent": round(
                    data[column].isna().mean() * 100, 2
                ),
            })

    missing = pd.DataFrame(missing_rows)

    duplicate_count = int(
        data.duplicated(subset=DUPLICATE_KEY, keep="first").sum()
    )

    now = pd.Timestamp.now(tz="UTC")
    future_count = int((parsed_time > now).sum())

    valid_time = parsed_time.dropna()

    pollutant_summary = (
        data.assign(
            parsed_timestamp=parsed_time,
            numeric_value=numeric_value,
        )
        .groupby("pollutant", dropna=False)
        .agg(
            observations=("value", "size"),
            sensors=("sensor_id", "nunique"),
            stations=("station", "nunique"),
            units=("unit", "nunique"),
            first_observation=("parsed_timestamp", "min"),
            last_observation=("parsed_timestamp", "max"),
            invalid_values=(
                "numeric_value",
                lambda values: int(values.isna().sum()),
            ),
        )
        .reset_index()
        .sort_values("observations", ascending=False)
    )

    return {
        "total_records": len(data),
        "date_min": valid_time.min() if not valid_time.empty else None,
        "date_max": valid_time.max() if not valid_time.empty else None,
        "pollutants": int(data["pollutant"].nunique()),
        "sensors": int(data["sensor_id"].nunique()),
        "stations": int(data["station"].nunique())
        if "station" in data.columns else 0,
        "duplicate_records": duplicate_count,
        "invalid_timestamps": int(parsed_time.isna().sum()),
        "invalid_values": int(numeric_value.isna().sum()),
        "negative_values": int((numeric_value < 0).sum()),
        "future_timestamps": future_count,
        "missing": missing,
        "pollutant_summary": pollutant_summary,
    }


@cache_data(ttl=300, max_entries=12, show_spinner=False)
def prepare_openaq_observations(raw):
    """Create a cleaned observation-level copy for ML preparation."""
    if raw.empty:
        return pd.DataFrame()

    data = raw.copy()

    missing_columns = [
        column for column in REQUIRED_COLUMNS
        if column not in data.columns
    ]
    if missing_columns:
        raise ValueError(
            f"OpenAQ data is missing required columns: {missing_columns}"
        )

    data["timestamp"] = pd.to_datetime(
        data["timestamp"], errors="coerce", utc=True
    )
    data["value"] = pd.to_numeric(data["value"], errors="coerce")

    data["sensor_id"] = pd.to_numeric(
        data["sensor_id"], errors="coerce"
    )

    data["pollutant"] = (
        data["pollutant"].fillna("").astype(str).str.strip().str.lower()
    )

    data["unit"] = (
        data["unit"].fillna("unit_not_reported").astype(str).str.strip()
        if "unit" in data.columns
        else "unit_not_reported"
    )

    data = data.replace([np.inf, -np.inf], np.nan)

    # Keep only rows with usable measurement identity and values.
    data = data.dropna(
        subset=["sensor_id", "timestamp", "value"]
    )
    data = data[
        (data["pollutant"] != "")
        & (data["value"] >= 0)
        & (data["timestamp"] <= pd.Timestamp.now(tz="UTC"))
    ].copy()

    # Remove duplicate sensor/pollutant/time combinations in this copy only.
    data = data.drop_duplicates(
        subset=DUPLICATE_KEY, keep="last"
    )

    data = data.sort_values(
        ["sensor_id", "pollutant", "unit", "timestamp"]
    ).reset_index(drop=True)

    # Calendar features are known at prediction time.
    data["year"] = data["timestamp"].dt.year
    data["month"] = data["timestamp"].dt.month
    data["day"] = data["timestamp"].dt.day
    data["day_of_week"] = data["timestamp"].dt.dayofweek
    data["hour"] = data["timestamp"].dt.hour

    return data


def build_daily_dataset(prepared):
    """Aggregate observations into daily sensor-level time series.

    Missing dates are deliberately not filled or interpolated.
    """
    if prepared.empty:
        return pd.DataFrame()

    data = prepared.copy()
    data["date"] = data["timestamp"].dt.floor("D")

    group_columns = ["sensor_id", "pollutant", "unit"]

    metadata_columns = [
        column for column in [
            "location_id", "station", "city", "latitude", "longitude"
        ]
        if column in data.columns
    ]

    aggregations = {
        "daily_mean": ("value", "mean"),
        "daily_min": ("value", "min"),
        "daily_max": ("value", "max"),
        "observations": ("value", "count"),
    }

    for column in metadata_columns:
        aggregations[column] = (column, "first")

    daily = (
        data.groupby(
            group_columns + ["date"],
            dropna=False,
        )
        .agg(**aggregations)
        .reset_index()
        .sort_values(group_columns + ["date"])
    )

    coverage = (
        daily.groupby(group_columns, dropna=False)
        .agg(
            first_day=("date", "min"),
            last_day=("date", "max"),
            days_present=("date", "nunique"),
        )
        .reset_index()
    )

    coverage["calendar_days"] = (
        (coverage["last_day"] - coverage["first_day"]).dt.days + 1
    )
    coverage["coverage_percent"] = (
        100 * coverage["days_present"]
        / coverage["calendar_days"].clip(lower=1)
    ).round(2)

    daily = daily.merge(
        coverage,
        on=group_columns,
        how="left",
    )

    daily["forecast_screening_candidate"] = (
        (daily["days_present"] >= 60)
        & (daily["coverage_percent"] >= 50)
    )

    return daily.reset_index(drop=True)


def prepare_phase4a():
    """Run the complete read-only Phase 4A preparation workflow."""
    raw = load_raw_openaq()
    report = inspect_openaq_data(raw)
    prepared = prepare_openaq_observations(raw)
    daily = build_daily_dataset(prepared)

    return {
        "raw": raw,
        "report": report,
        "prepared": prepared,
        "daily": daily,
    }
