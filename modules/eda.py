
"""Exploratory data analysis helpers for OpenAQ observations."""

import pandas as pd


def prepare_data(df):
    """Prepare a copy for analysis."""

    if df is None or df.empty:
        return pd.DataFrame()

    data = df.copy()

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce",
    )

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        errors="coerce",
        utc=True,
    )

    data = data.dropna(
        subset=["value", "timestamp", "pollutant"]
    )

    if "unit" not in data.columns:
        data["unit"] = "unknown"

    data["unit"] = (
        data["unit"]
        .fillna("unknown")
        .astype(str)
    )

    return data


def pollutant_summary(df):

    data = prepare_data(df)

    if data.empty:
        return pd.DataFrame()

    return (
        data.groupby(
            ["pollutant", "unit"],
            dropna=False,
        )["value"]
        .agg(
            observations="count",
            mean="mean",
            median="median",
            minimum="min",
            maximum="max",
            standard_deviation="std",
        )
        .round(3)
        .reset_index()
    )


def station_comparison(df):

    data = prepare_data(df)

    if data.empty:
        return pd.DataFrame()

    if "station" not in data.columns:
        data["station"] = "Unknown station"

    return (
        data.groupby(
            ["station", "pollutant", "unit"],
            dropna=False,
        )["value"]
        .agg(
            average="mean",
            maximum="max",
            observations="count",
        )
        .round(3)
        .reset_index()
        .sort_values("average", ascending=False)
    )



def pollutant_trend(df, frequency="D"):

    data = prepare_data(df)

    if data.empty:
        return pd.DataFrame()

    # Convert monthly aliases to the format expected by Period.
    frequency = str(frequency).upper().strip()

    frequency_aliases = {
        "D": "D",
        "W": "W",
        "M": "M",
        "ME": "M",
        "MONTHLY": "M",
        "DAILY": "D",
        "WEEKLY": "W",
    }

    if frequency not in frequency_aliases:
        raise ValueError(
            "Frequency must be D (daily), W (weekly), or M (monthly)."
        )

    period_frequency = frequency_aliases[frequency]

    data["period"] = (
        data["timestamp"]
        .dt.tz_convert(None)
        .dt.to_period(period_frequency)
        .dt.to_timestamp()
    )

    result = (
        data.groupby(
            ["period", "pollutant", "unit"],
            dropna=False,
        )["value"]
        .mean()
        .reset_index()
        .rename(columns={"value": "average_value"})
    )

    return result


def daily_pollutant_trend(df):
    """Backward-compatible daily trend function."""

    return pollutant_trend(df, "D")


def weekly_pollutant_trend(df):
    return pollutant_trend(df, "W")


def monthly_pollutant_trend(df):
    return pollutant_trend(df, "ME")


def pollutant_correlation(df):

    data = prepare_data(df)

    if data.empty:
        return pd.DataFrame()

    if "location_id" in data.columns:
        data["analysis_location"] = (
            data["location_id"].astype(str)
        )
    elif "station" in data.columns:
        data["analysis_location"] = (
            data["station"].astype(str)
        )
    else:
        data["analysis_location"] = "Unknown location"

    data["hour"] = (
        data["timestamp"]
        .dt.floor("h")
    )

    data["pollutant_series"] = (
        data["pollutant"].astype(str)
        + " ("
        + data["unit"].astype(str)
        + ")"
    )

    grouped = (
        data.groupby(
            [
                "analysis_location",
                "hour",
                "pollutant_series",
            ]
        )["value"]
        .mean()
        .reset_index()
    )

    pivot = grouped.pivot_table(
        index=["analysis_location", "hour"],
        columns="pollutant_series",
        values="value",
        aggfunc="mean",
    )

    if pivot.shape[1] < 2:
        return pd.DataFrame()

    return pivot.corr(
        min_periods=3
    ).round(3)
