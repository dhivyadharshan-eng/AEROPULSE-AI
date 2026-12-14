
"""Phase 10B: recurring temporal pollution pattern analysis.

Read-only analysis of real OpenAQ observations. Timestamps are analysed in
UTC because the source data does not guarantee a station-local timezone.
Historical uploads and simulated IoT readings are never included.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from modules.cache_utils import cache_data

REQUIRED_COLUMNS = {"station", "timestamp", "pollutant", "value"}
WEEKDAY_NAMES = [
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday",
]


def _empty(message: str) -> dict:
    empty = pd.DataFrame()
    return {
        "stations": empty,
        "hourly_profile": empty,
        "weekday_profile": empty,
        "daily_profile": empty,
        "as_of": None,
        "message": message,
    }


@cache_data(ttl=300, max_entries=12, show_spinner=False)
def analyze_pollution_patterns(
    observations: pd.DataFrame,
    pollutant: str | None = None,
    window_days: int = 30,
    minimum_observations: int = 24,
) -> dict:
    """Summarize hourly, weekday, daily and recurring station patterns.

    The analysis window ends at the latest valid observation, not wall-clock
    time. Missing hours/days are not filled or interpolated. A recurring peak
    hour is reported only when the same hour is the daily peak on at least
    30% of days with sufficient hourly coverage.
    """
    if observations is None or observations.empty:
        return _empty("No real OpenAQ observations are available.")

    missing = REQUIRED_COLUMNS - set(observations.columns)
    if missing:
        raise ValueError(
            "OpenAQ observations are missing required columns: "
            + ", ".join(sorted(missing))
        )

    if not 1 <= int(window_days) <= 365:
        raise ValueError("window_days must be between 1 and 365.")

    if not 1 <= int(minimum_observations) <= 100000:
        raise ValueError(
            "minimum_observations must be between 1 and 100000."
        )

    data = observations.copy()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"], errors="coerce", utc=True
    )
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    data["station"] = (
        data["station"].fillna("Unknown station").astype(str).str.strip()
    )
    data["pollutant"] = (
        data["pollutant"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.lower()
    )

    if "unit" in data.columns:
        data["unit"] = (
            data["unit"].fillna("unit not reported").astype(str).str.strip()
        )
    else:
        data["unit"] = "unit not reported"

    data = data.replace([np.inf, -np.inf], np.nan)
    data = data.dropna(subset=["timestamp", "value"])
    data = data[
        (data["value"] >= 0)
        & data["station"].ne("")
        & data["pollutant"].ne("")
    ].copy()

    if data.empty:
        return _empty(
            "No valid non-negative OpenAQ measurements were found."
        )

    as_of = data["timestamp"].max()
    start = as_of - pd.Timedelta(days=int(window_days) - 1)

    data = data[data["timestamp"].between(start, as_of)].copy()

    if pollutant is not None:
        data = data[
            data["pollutant"].eq(str(pollutant).strip().lower())
        ]

    if data.empty:
        result = _empty(
            "No observations match the selected pollutant and analysis window."
        )
        result["as_of"] = as_of
        return result

    data["date"] = data["timestamp"].dt.floor("D")
    data["hour"] = data["timestamp"].dt.hour
    data["weekday"] = data["timestamp"].dt.dayofweek

    group_keys = ["station", "pollutant", "unit"]

    hourly = (
        data.groupby(group_keys + ["hour"], dropna=False)
        .agg(
            mean_value=("value", "mean"),
            median_value=("value", "median"),
            readings=("value", "size"),
        )
        .reset_index()
    )

    weekday = (
        data.groupby(group_keys + ["weekday"], dropna=False)
        .agg(
            mean_value=("value", "mean"),
            readings=("value", "size"),
        )
        .reset_index()
    )

    weekday["weekday_name"] = weekday["weekday"].map(
        dict(enumerate(WEEKDAY_NAMES))
    )

    daily = (
        data.groupby(group_keys + ["date"], dropna=False)
        .agg(
            daily_mean=("value", "mean"),
            daily_max=("value", "max"),
            readings=("value", "size"),
        )
        .reset_index()
        .sort_values(group_keys + ["date"])
    )

    rows = []

    for keys, group in data.groupby(group_keys, dropna=False):
        station, pollutant_name, unit_name = keys

        daily_group = daily[
            daily["station"].eq(station)
            & daily["pollutant"].eq(pollutant_name)
            & daily["unit"].eq(unit_name)
        ].sort_values("date")

        hourly_group = hourly[
            hourly["station"].eq(station)
            & hourly["pollutant"].eq(pollutant_name)
            & hourly["unit"].eq(unit_name)
        ]

        count = int(len(group))

        if count < int(minimum_observations):
            continue

        hour_means = hourly_group.set_index("hour")["mean_value"]

        peak_hour = (
            int(hour_means.idxmax())
            if not hour_means.empty
            else np.nan
        )

        # Each date needs at least three distinct observed hours.
        day_hour = (
            group.groupby(["date", "hour"])["value"]
            .mean()
            .reset_index()
        )

        valid_days = 0
        peak_counts: dict[int, int] = {}

        for _, day_values in day_hour.groupby("date"):
            if day_values["hour"].nunique() < 3:
                continue

            valid_days += 1
            peak = int(
                day_values.loc[day_values["value"].idxmax(), "hour"]
            )
            peak_counts[peak] = peak_counts.get(peak, 0) + 1

        recurring_hour = np.nan
        recurring_share = np.nan

        if valid_days:
            recurring_hour = int(
                max(peak_counts, key=peak_counts.get)
            )
            recurring_share = (
                peak_counts[recurring_hour] / valid_days * 100.0
            )

            if recurring_share < 30.0:
                recurring_hour = np.nan

        mean_value = float(group["value"].mean())
        std_value = float(group["value"].std(ddof=0))

        cv = (
            std_value / abs(mean_value) * 100.0
            if mean_value
            else np.nan
        )

        daily_values = daily_group["daily_mean"].dropna()
        trend_pct = np.nan

        if len(daily_values) >= 3:
            x = np.arange(len(daily_values), dtype=float)
            slope = float(
                np.polyfit(
                    x,
                    daily_values.to_numpy(dtype=float),
                    1,
                )[0]
            )
            baseline = float(daily_values.mean())

            trend_pct = (
                slope / abs(baseline) * 100.0
                if baseline
                else np.nan
            )

        weekday_values = group.loc[
            group["weekday"] < 5, "value"
        ]
        weekend_values = group.loc[
            group["weekday"] >= 5, "value"
        ]

        weekday_mean = (
            float(weekday_values.mean())
            if not weekday_values.empty
            else np.nan
        )

        weekend_mean = (
            float(weekend_values.mean())
            if not weekend_values.empty
            else np.nan
        )

        weekend_diff = np.nan

        if (
            pd.notna(weekday_mean)
            and pd.notna(weekend_mean)
            and weekday_mean != 0
        ):
            weekend_diff = (
                (weekend_mean - weekday_mean)
                / abs(weekday_mean)
                * 100.0
            )

        if pd.notna(trend_pct) and trend_pct >= 1.0:
            trend_label = "Gradually increasing"
        elif pd.notna(trend_pct) and trend_pct <= -1.0:
            trend_label = "Gradually decreasing"
        elif pd.notna(trend_pct):
            trend_label = "Broadly stable"
        else:
            trend_label = "Insufficient daily coverage"

        pattern_parts = [trend_label]

        if pd.notna(recurring_hour):
            pattern_parts.append(
                f"recurring daily peak around "
                f"{int(recurring_hour):02d}:00 UTC"
            )

        if pd.notna(weekend_diff) and abs(weekend_diff) >= 15:
            pattern_parts.append(
                "higher on weekends"
                if weekend_diff > 0
                else "lower on weekends"
            )

        rows.append({
            "station": station,
            "pollutant": pollutant_name,
            "unit": unit_name,
            "observations": count,
            "active_days": int(group["date"].nunique()),
            "mean_value": mean_value,
            "median_value": float(group["value"].median()),
            "variability_cv_percent": cv,
            "overall_peak_hour_utc": peak_hour,
            "recurring_peak_hour_utc": recurring_hour,
            "recurring_peak_share_percent": recurring_share,
            "weekday_mean": weekday_mean,
            "weekend_mean": weekend_mean,
            "weekend_difference_percent": weekend_diff,
            "daily_trend_percent_per_day": trend_pct,
            "trend": trend_label,
            "pattern_summary": "; ".join(pattern_parts) + ".",
        })

    stations = pd.DataFrame(rows)

    if stations.empty:
        result = _empty(
            "No station/pollutant groups meet the minimum "
            "observation requirement."
        )
        result["as_of"] = as_of
        return result

    stations = stations.sort_values(
        ["observations", "mean_value"],
        ascending=[False, False],
    ).reset_index(drop=True)

    return {
        "stations": stations,
        "hourly_profile": hourly,
        "weekday_profile": weekday,
        "daily_profile": daily,
        "as_of": as_of,
        "window_start": start,
        "window_days": int(window_days),
        "message": (
            "Temporal patterns are descriptive summaries of real OpenAQ "
            "observations. All timestamps are interpreted in UTC."
        ),
    }
