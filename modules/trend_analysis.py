
"""Time-series trend analysis for historical and simulated readings."""

import pandas as pd


def daily_trend(df, pollutant="pm25"):
    if df.empty or pollutant not in df:
        return pd.DataFrame()

    data = df.dropna(subset=["timestamp", pollutant]).copy()

    if data.empty:
        return pd.DataFrame()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"], utc=True, errors="coerce"
    )

    data = data.dropna(subset=["timestamp"])
    data = data.set_index("timestamp")

    return (
        data[pollutant]
        .resample("D")
        .mean()
        .dropna()
        .to_frame(name=pollutant)
    )


def hourly_trend(df, pollutant="pm25"):
    if df.empty or pollutant not in df:
        return pd.DataFrame()

    data = df.dropna(subset=["timestamp", pollutant]).copy()

    if data.empty:
        return pd.DataFrame()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"], utc=True, errors="coerce"
    )

    data = data.dropna(subset=["timestamp"]).set_index("timestamp")

    return (
        data[pollutant]
        .resample("h")
        .mean()
        .dropna()
        .to_frame(name=pollutant)
    )


def monthly_trend(df, pollutant="pm25"):
    if df.empty or pollutant not in df:
        return pd.DataFrame()

    data = df.dropna(subset=["timestamp", pollutant]).copy()

    if data.empty:
        return pd.DataFrame()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"], utc=True, errors="coerce"
    )

    data = data.dropna(subset=["timestamp"]).set_index("timestamp")

    return (
        data[pollutant]
        .resample("MS")
        .mean()
        .dropna()
        .to_frame(name=pollutant)
    )


def trend_summary(df, pollutant="pm25"):
    """Return a simple descriptive summary of the observed series."""

    if df.empty or pollutant not in df:
        return None

    values = pd.to_numeric(
        df[pollutant], errors="coerce"
    ).dropna()

    if len(values) < 2:
        return None

    first = float(values.iloc[0])
    last = float(values.iloc[-1])
    mean = float(values.mean())

    change = last - first

    if change > 0.5:
        direction = "Increasing"
    elif change < -0.5:
        direction = "Decreasing"
    else:
        direction = "Relatively stable"

    percentage = (
        (change / abs(first)) * 100
        if first != 0
        else None
    )

    return {
        "direction": direction,
        "first": first,
        "last": last,
        "mean": mean,
        "change": change,
        "percentage_change": percentage,
        "minimum": float(values.min()),
        "maximum": float(values.max()),
        "observations": len(values),
    }
