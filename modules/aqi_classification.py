
"""
AEROPULSE AI - Phase 4C
Indian CPCB AQI Classification

Uses real OpenAQ observations only.
Does not modify the original database.

24-hour pollutants: minimum 18 valid hourly averages.
8-hour pollutants: minimum 6 valid hourly averages.
Overall AQI: minimum 3 valid pollutants, including PM2.5 or PM10.
"""

import numpy as np
import pandas as pd


# CPCB concentration and AQI breakpoints.
# Concentrations at or above the final breakpoint are reported
# as a lower-bound Severe sub-index (401), not an exact value.

CPCB_BREAKPOINTS = {
    "pm25": {
        "unit": "ug/m3",
        "averaging_hours": 24,
        "concentration": [0, 30, 60, 90, 120, 250],
        "index": [0, 50, 100, 200, 300, 400],
    },
    "pm10": {
        "unit": "ug/m3",
        "averaging_hours": 24,
        "concentration": [0, 50, 100, 250, 350, 430],
        "index": [0, 50, 100, 200, 300, 400],
    },
    "no2": {
        "unit": "ug/m3",
        "averaging_hours": 24,
        "concentration": [0, 40, 80, 180, 280, 400],
        "index": [0, 50, 100, 200, 300, 400],
    },
    "so2": {
        "unit": "ug/m3",
        "averaging_hours": 24,
        "concentration": [0, 40, 80, 380, 800, 1600],
        "index": [0, 50, 100, 200, 300, 400],
    },
    "nh3": {
        "unit": "ug/m3",
        "averaging_hours": 24,
        "concentration": [0, 200, 400, 800, 1200, 1800],
        "index": [0, 50, 100, 200, 300, 400],
    },
    "pb": {
        "unit": "ug/m3",
        "averaging_hours": 24,
        "concentration": [0, 0.5, 1, 2, 3, 3.5],
        "index": [0, 50, 100, 200, 300, 400],
    },
    "o3": {
        "unit": "ug/m3",
        "averaging_hours": 8,
        "concentration": [0, 50, 100, 168, 208, 748],
        "index": [0, 50, 100, 200, 300, 400],
    },
    "co": {
        "unit": "mg/m3",
        "averaging_hours": 8,
        "concentration": [0, 1, 2, 10, 17, 34],
        "index": [0, 50, 100, 200, 300, 400],
    },
}


CATEGORY_RANGES = [
    (0, 50, "Good"),
    (51, 100, "Satisfactory"),
    (101, 200, "Moderate"),
    (201, 300, "Poor"),
    (301, 400, "Very Poor"),
    (401, 500, "Severe"),
]


HEALTH_IMPACTS = {
    "Good": "Minimal impact.",
    "Satisfactory": "Minor breathing discomfort to sensitive people.",
    "Moderate": (
        "Breathing discomfort to people with lung disease, "
        "asthma, children and older adults."
    ),
    "Poor": "Breathing discomfort on prolonged exposure.",
    "Very Poor": (
        "Increased risk of respiratory illness on prolonged exposure."
    ),
    "Severe": (
        "Respiratory effects may occur even in healthy people; "
        "serious effects are possible for people with existing illness."
    ),
}


def normalize_unit(unit):
    """Normalize unit spelling without converting physical units."""

    value = str(unit).strip().lower()
    value = value.replace("μ", "µ").replace(" ", "")
    value = value.replace("³", "3")

    aliases = {
        "µg/m3": "ug/m3",
        "ug/m^3": "ug/m3",
        "mg/m^3": "mg/m3",
    }

    return aliases.get(value, value)


def calculate_subindex(pollutant, concentration):
    """Calculate a pollutant sub-index using linear interpolation."""

    pollutant = str(pollutant).strip().lower()

    if pollutant not in CPCB_BREAKPOINTS:
        return np.nan

    try:
        concentration = float(concentration)
    except (TypeError, ValueError):
        return np.nan

    if not np.isfinite(concentration) or concentration < 0:
        return np.nan

    config = CPCB_BREAKPOINTS[pollutant]
    concentrations = config["concentration"]
    indices = config["index"]

    if concentration >= concentrations[-1]:
        return 401

    return int(round(np.interp(
        concentration,
        concentrations,
        indices,
    )))


def get_aqi_category(aqi):
    """Return the CPCB AQI category."""

    if pd.isna(aqi):
        return "Unavailable"

    for lower, upper, category in CATEGORY_RANGES:
        if lower <= aqi <= upper:
            return category

    return "Severe" if aqi > 500 else "Unavailable"


def _daily_sensor_averages(group, pollutant):
    """
    Convert one sensor's observations into daily CPCB-compatible averages.

    The returned DataFrame always contains:
    date, concentration, valid_hours.
    """

    config = CPCB_BREAKPOINTS[pollutant]
    averaging_hours = config["averaging_hours"]

    frame = group.copy()

    frame["timestamp"] = pd.to_datetime(
        frame["timestamp"],
        utc=True,
        errors="coerce",
    )

    frame["value"] = pd.to_numeric(
        frame["value"],
        errors="coerce",
    )

    frame = frame.dropna(
        subset=["timestamp", "value"]
    )

    if frame.empty:
        return pd.DataFrame(
            columns=["date", "concentration", "valid_hours"]
        )

    # Aggregate measurements into hourly averages.
    hourly = (
        frame.set_index("timestamp")["value"]
        .resample("h")
        .mean()
    )

    if averaging_hours == 24:

        # CPCB 24-hour averaging:
        # Require at least 18 valid hourly averages per day.
        daily = hourly.resample("D").agg(
            concentration="mean",
            valid_hours="count",
        )

        daily = daily[
            daily["valid_hours"] >= 18
        ]

        daily = daily.reset_index()

        # Reset index normally produces a timestamp column.
        daily = daily.rename(
            columns={"timestamp": "date"}
        )

    else:

        # CPCB 8-hour averaging:
        # Require at least 6 valid hourly averages.
        rolling = hourly.rolling(
            window="8h",
            min_periods=6,
        ).mean()

        valid = rolling.dropna().to_frame(
            name="concentration"
        )

        if valid.empty:
            return pd.DataFrame(
                columns=["date", "concentration", "valid_hours"]
            )

        valid["date"] = valid.index.floor("D")

        # Use the latest valid 8-hour average for each day.
        daily = (
            valid.groupby("date")
            .tail(1)
            .reset_index(drop=True)
        )

        daily["valid_hours"] = 6

    # Ensure consistent output columns.
    required_columns = [
        "date",
        "concentration",
        "valid_hours",
    ]

    for column in required_columns:
        if column not in daily.columns:
            raise ValueError(
                f"Daily aggregation did not produce {column}"
            )

    return daily[required_columns]


def build_cpcb_aqi(prepared):
    """
    Calculate pollutant sub-indices and eligible station AQI values.

    Returns:
        subindices: pollutant sub-index records
        overall: station/day AQI records
        excluded: unsupported pollutant/unit combinations
    """

    empty = pd.DataFrame()

    if prepared is None or prepared.empty:
        return empty, empty, empty

    data = prepared.copy()

    required = [
        "timestamp",
        "value",
        "pollutant",
        "unit",
        "sensor_id",
    ]

    missing = [
        column for column in required
        if column not in data.columns
    ]

    if missing:
        raise ValueError(
            f"Prepared observations are missing columns: {missing}"
        )

    if "location_id" not in data.columns:
        data["location_id"] = data.get(
            "station", "Unknown"
        )

    if "station" not in data.columns:
        data["station"] = "Unknown station"

    if "city" not in data.columns:
        data["city"] = "Unknown"

    data["pollutant"] = (
        data["pollutant"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    data["normalized_unit"] = data["unit"].apply(
        normalize_unit
    )

    supported_rows = []
    excluded_rows = []

    # Keep only supported pollutants with compatible units.
    for _, row in data.iterrows():

        pollutant = row["pollutant"]

        if pollutant not in CPCB_BREAKPOINTS:
            excluded_rows.append({
                "pollutant": pollutant,
                "unit": row["unit"],
                "reason": "Not included in the CPCB AQI pollutant set",
            })
            continue

        expected_unit = CPCB_BREAKPOINTS[pollutant]["unit"]

        if row["normalized_unit"] != expected_unit:
            excluded_rows.append({
                "pollutant": pollutant,
                "unit": row["unit"],
                "reason": (
                    f"Unit mismatch; required unit is {expected_unit}"
                ),
            })
            continue

        supported_rows.append(row.to_dict())

    if not supported_rows:
        excluded = (
            pd.DataFrame(excluded_rows).drop_duplicates()
            if excluded_rows else empty
        )
        return empty, empty, excluded

    supported = pd.DataFrame(supported_rows)

    results = []

    # Calculate daily sub-indices separately for each sensor.
    for (sensor_id, pollutant), group in supported.groupby(
        ["sensor_id", "pollutant"]
    ):

        daily = _daily_sensor_averages(
            group,
            pollutant,
        )

        if daily.empty:
            continue

        first = group.iloc[0]

        for _, row in daily.iterrows():

            subindex = calculate_subindex(
                pollutant,
                row["concentration"],
            )

            results.append({
                "location_id": first["location_id"],
                "station": first["station"],
                "city": first["city"],
                "sensor_id": sensor_id,
                "date": row["date"],
                "pollutant": pollutant,
                "concentration": row["concentration"],
                "unit": CPCB_BREAKPOINTS[pollutant]["unit"],
                "averaging_hours": CPCB_BREAKPOINTS[pollutant][
                    "averaging_hours"
                ],
                "valid_hours": row["valid_hours"],
                "sub_index": subindex,
                "category": get_aqi_category(subindex),
            })

    subindices = pd.DataFrame(results)

    if subindices.empty:
        excluded = (
            pd.DataFrame(excluded_rows).drop_duplicates()
            if excluded_rows else empty
        )
        return subindices, empty, excluded

    # Aggregate multiple sensors measuring the same pollutant
    # at the same station and date.
    station_pollutants = (
        subindices.groupby(
            [
                "location_id",
                "station",
                "city",
                "date",
                "pollutant",
            ],
            dropna=False,
        )
        .agg(
            concentration=("concentration", "mean"),
            sub_index=("sub_index", "max"),
            unit=("unit", "first"),
            averaging_hours=("averaging_hours", "first"),
            sensors=("sensor_id", "nunique"),
        )
        .reset_index()
    )

    overall_rows = []

    for (
        location_id,
        station,
        city,
        date,
    ), group in station_pollutants.groupby(
        ["location_id", "station", "city", "date"],
        dropna=False,
    ):

        pollutant_count = group["pollutant"].nunique()

        has_particulate = bool(
            group["pollutant"].isin(
                ["pm25", "pm10"]
            ).any()
        )

        eligible = (
            pollutant_count >= 3
            and has_particulate
        )

        if eligible:

            aqi = int(group["sub_index"].max())

            category = get_aqi_category(aqi)

            dominant = group.loc[
                group["sub_index"].idxmax(),
                "pollutant",
            ]

            health_impact = HEALTH_IMPACTS.get(
                category,
                "Health impact unavailable.",
            )

        else:

            aqi = np.nan
            category = "Insufficient data"
            dominant = "Unavailable"

            health_impact = (
                "Overall AQI not calculated. At least three valid "
                "pollutants, including PM2.5 or PM10, are required."
            )

        overall_rows.append({
            "location_id": location_id,
            "station": station,
            "city": city,
            "date": date,
            "valid_pollutants": pollutant_count,
            "has_pm_pollutant": has_particulate,
            "overall_aqi_eligible": eligible,
            "overall_aqi": aqi,
            "category": category,
            "dominant_pollutant": dominant,
            "health_impact": health_impact,
        })

    overall = pd.DataFrame(overall_rows)

    excluded = (
        pd.DataFrame(excluded_rows).drop_duplicates()
        if excluded_rows else empty
    )

    return subindices, overall, excluded
