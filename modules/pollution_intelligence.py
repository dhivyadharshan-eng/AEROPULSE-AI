"""Phase 8A: explainable station-level pollution intelligence.

Uses real OpenAQ observations only. This module does not modify stored data,
does not combine historical uploads or simulated IoT readings, and does not
claim that relative station rankings are official regulatory classifications.
"""

import numpy as np
import pandas as pd

from modules.cache_utils import cache_data


REQUIRED_COLUMNS = {"station", "timestamp", "pollutant", "value"}


@cache_data(ttl=300, max_entries=12, show_spinner=False)
def analyze_pollution_intelligence(
    observations: pd.DataFrame,
    pm25_threshold: float = 60.0,
    minimum_days_per_window: int = 2,
) -> dict:
    """Compare each station's latest 7-day mean with its previous 7-day mean.

    The analysis window is anchored to the latest timestamp in the supplied
    OpenAQ dataset, not the computer clock. A station/pollutant is comparable
    only when both windows contain the configured number of distinct days.
    Peer ranking is calculated separately for each pollutant and unit.
    """
    empty = pd.DataFrame()
    if observations is None or observations.empty:
        return {"stations": empty, "daily": empty, "as_of": None,
                "message": "No real OpenAQ observations are available."}

    missing = REQUIRED_COLUMNS - set(observations.columns)
    if missing:
        raise ValueError(
            "OpenAQ observations are missing required columns: "
            + ", ".join(sorted(missing))
        )

    data = observations.copy()
    data["timestamp"] = pd.to_datetime(
        data["timestamp"], errors="coerce", utc=True
    )
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    data["pollutant"] = (
        data["pollutant"].fillna("").astype(str).str.strip().str.lower()
    )
    data["unit"] = (
        data["unit"].fillna("unit not reported").astype(str).str.strip()
        if "unit" in data.columns else "unit not reported"
    )
    data["station"] = data["station"].fillna("Unknown station").astype(str)
    data = data.replace([np.inf, -np.inf], np.nan).dropna(
        subset=["timestamp", "value"]
    )
    data = data[(data["value"] >= 0) & (data["pollutant"] != "")].copy()

    if data.empty:
        return {"stations": empty, "daily": empty, "as_of": None,
                "message": "No valid non-negative OpenAQ measurements were found."}

    as_of = data["timestamp"].max().floor("D")
    latest_start = as_of - pd.Timedelta(days=6)
    previous_end = latest_start - pd.Timedelta(days=1)
    previous_start = as_of - pd.Timedelta(days=13)

    data["date"] = data["timestamp"].dt.floor("D")
    metadata = [
        c for c in ["location_id", "city", "latitude", "longitude"]
        if c in data.columns
    ]
    daily = (
        data.groupby(
            ["station", "pollutant", "unit", "date"], dropna=False
        )
        .agg(
            daily_mean=("value", "mean"),
            daily_max=("value", "max"),
            readings=("value", "count"),
            **{c: (c, "first") for c in metadata},
        )
        .reset_index()
    )

    rows = []
    group_cols = ["station", "pollutant", "unit"]
    for keys, group in daily.groupby(group_cols, dropna=False):
        station, pollutant, unit = keys
        recent = group[
            (group["date"] >= latest_start) & (group["date"] <= as_of)
        ]
        previous = group[
            (group["date"] >= previous_start) & (group["date"] <= previous_end)
        ]

        recent_days = int(recent["date"].nunique())
        previous_days = int(previous["date"].nunique())
        current_mean = (
            float(recent["daily_mean"].mean())
            if recent_days >= minimum_days_per_window else np.nan
        )
        previous_mean = (
            float(previous["daily_mean"].mean())
            if previous_days >= minimum_days_per_window else np.nan
        )

        if pd.isna(current_mean) or pd.isna(previous_mean):
            trend = "Insufficient data"
            change_pct = np.nan
        else:
            change_pct = (
                (current_mean - previous_mean) / abs(previous_mean) * 100
                if previous_mean != 0 else np.nan
            )
            if pd.isna(change_pct):
                trend = "Baseline is zero"
            elif change_pct >= 10:
                trend = "Increasing"
            elif change_pct <= -10:
                trend = "Decreasing"
            else:
                trend = "Relatively stable"

        latest_date = group["date"].max()
        row = {
            "station": station,
            "pollutant": pollutant,
            "unit": unit,
            "latest_7d_mean": current_mean,
            "previous_7d_mean": previous_mean,
            "change_percent": change_pct,
            "trend": trend,
            "latest_window_days": recent_days,
            "previous_window_days": previous_days,
            "latest_observation_date": latest_date,
            "data_age_days": int((as_of - latest_date).days),
            "latest_window_readings": int(recent["readings"].sum()),
        }
        for col in metadata:
            row[col] = group[col].dropna().iloc[0] if group[col].notna().any() else np.nan
        rows.append(row)

    result = pd.DataFrame(rows)
    if result.empty:
        return {"stations": empty, "daily": daily, "as_of": as_of,
                "message": "No station-level groups could be analysed."}

    result["peer_percentile"] = np.nan
    result["peer_median"] = np.nan
    result["relative_hotspot"] = False
    result["high_pm25_concentration"] = False

    valid_mask = result["latest_7d_mean"].notna()
    for (pollutant, unit), indexes in result[valid_mask].groupby(
        ["pollutant", "unit"]
    ).groups.items():
        values = result.loc[indexes, "latest_7d_mean"]
        result.loc[indexes, "peer_median"] = float(values.median())
        # Percentile rank is descriptive and only meaningful within this
        # pollutant/unit peer group.
        result.loc[indexes, "peer_percentile"] = values.rank(
            pct=True, method="average"
        ) * 100
        if len(values) >= 2:
            cutoff = float(values.quantile(0.75))
            result.loc[indexes, "relative_hotspot"] = values >= cutoff

    pm_mask = result["pollutant"].eq("pm25")
    result.loc[pm_mask, "high_pm25_concentration"] = (
        result.loc[pm_mask, "latest_7d_mean"] >= float(pm25_threshold)
    )

    explanations = []
    for _, row in result.iterrows():
        if pd.isna(row["latest_7d_mean"]):
            explanation = (
                f"Not enough observations in both comparison windows "
                f"({int(row['latest_window_days'])} recent days; "
                f"{int(row['previous_window_days'])} previous days)."
            )
        else:
            parts = [
                f"7-day mean {row['latest_7d_mean']:.2f} {row['unit']}"
            ]
            if pd.notna(row["change_percent"]):
                parts.append(
                    f"{row['change_percent']:+.1f}% versus the preceding 7 days"
                )
            parts.append(f"trend: {row['trend'].lower()}")
            if bool(row["relative_hotspot"]):
                parts.append("among the highest readings in its pollutant peer group")
            if bool(row["high_pm25_concentration"]):
                parts.append(
                    f"above the configurable PM2.5 screening threshold "
                    f"of {float(pm25_threshold):g} {row['unit']}"
                )
            explanation = "; ".join(parts) + "."
        explanations.append(explanation)

    result["explanation"] = explanations
    result["status"] = np.select(
        [
            result["latest_7d_mean"].isna(),
            result["high_pm25_concentration"],
            result["relative_hotspot"],
        ],
        ["Insufficient data", "Elevated PM2.5 screening level", "Relative hotspot"],
        default="No current hotspot signal",
    )
    result = result.sort_values(
        ["relative_hotspot", "high_pm25_concentration", "latest_7d_mean"],
        ascending=[False, False, False],
        na_position="last",
    ).reset_index(drop=True)

    return {
        "stations": result,
        "daily": daily,
        "as_of": as_of,
        "latest_window_start": latest_start,
        "previous_window_start": previous_start,
        "previous_window_end": previous_end,
        "message": (
            "Comparisons use real OpenAQ observations only. Relative hotspot "
            "means high compared with available stations for the same "
            "pollutant and unit; it is not an official regulatory category."
        ),
    }
