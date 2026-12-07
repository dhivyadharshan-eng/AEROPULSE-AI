
import pandas as pd


def pollutant_summary(df):

    if df.empty:
        return pd.DataFrame()

    return (
        df.groupby("pollutant")["value"]
        .agg(
            count="count",
            mean="mean",
            median="median",
            minimum="min",
            maximum="max",
            std="std"
        )
        .round(2)
        .reset_index()
    )


def station_comparison(df):

    if df.empty:
        return pd.DataFrame()

    return (
        df.groupby(["station", "pollutant"])["value"]
        .agg(
            average="mean",
            maximum="max",
            observations="count"
        )
        .round(2)
        .reset_index()
    )


def daily_pollutant_trend(df):

    if df.empty:
        return pd.DataFrame()

    data = df.copy()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        utc=True
    )

    data["date"] = (
        data["timestamp"].dt.floor("D")
    )

    return (
        data.groupby(
            ["date", "pollutant"]
        )["value"]
        .mean()
        .reset_index()
    )


def pollutant_correlation(df):

    if df.empty:
        return pd.DataFrame()

    pivot = df.pivot_table(
        index="timestamp",
        columns="pollutant",
        values="value",
        aggfunc="mean"
    )

    return pivot.corr().round(3)
