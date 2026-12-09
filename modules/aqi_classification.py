
"""Phase 4C — Indian CPCB AQI classification.

Uses compatible real OpenAQ measurements only.
Raw observations are never modified.

24-hour pollutants require at least 18 valid hourly averages.
8-hour pollutants require at least 6 valid hourly averages.
Overall AQI requires at least 3 pollutants, including PM2.5 or PM10.
"""

import numpy as np
import pandas as pd


# CPCB concentration breakpoints and corresponding AQI breakpoints.
# Severe concentrations are open-ended in the published table.
# For that range, 401 is reported as a lower-bound sub-index only.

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
    "Poor": (
        "Breathing discomfort to people on prolonged exposure."
    ),
    "Very Poor": (
        "Increased risk of respiratory illness on prolonged exposure."
    ),
    "Severe": (
        "Respiratory effects may occur even in healthy people; "
        "serious effects are possible for people with existing illness."
    ),
}


def normalize_unit(unit):
    """Normalize common spellings without converting physical units."""

    value = str(unit).strip().lower()
    value = value.replace("μ", "µ").replace(" ", "")
    value = value.replace("³", "3")

    aliases = {
        "µg/m3": "ug/m3",
        "μg/m3": "ug/m3",
        "ug/m^3": "ug/m3",
        "mg/m^3": "mg/m3",
        "mg/m3": "mg/m3",
    }

    return aliases.get(value, value)


def calculate_subindex(pollutant, concentration):
    """Calculate CPCB pollutant sub-index using linear interpolation."""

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
    concentration_points = config["concentration"]
    index_points = config["index"]

    if concentration >= concentration_points[-1]:
        # The CPCB table specifies an open-ended Severe category.
        # Do not invent an upper concentration breakpoint.
        return 401

    return int(round(np.interp(
        concentration,
        concentration_points,
        index_points,
    )))


def get_aqi_category(aqi):
    """Return the six-category CPCB AQI label."""

    if pd.isna(aqi):
        return "Unavailable"

    for lower, upper, category in CATEGORY_RANGES:
        if lower <= aqi <= upper:
            return category

    return "Severe" if aqi > 500 else "Unavailable"


def _daily_sensor_averages(group, pollutant):
    """Build daily CPCB-compatible averages from hourly sensor values."""

    config = CPCB_BREAKPOINTS[pollutant]
    averaging_hours = config["averaging_hours"]

    frame = group.copy()
    frame["timestamp"] = pd.to_datetime(
        frame["timestamp"], utc=True, errors="coerce"
    )
    frame["value"] = pd.to_numeric(
        frame["value"], errors="coerce"
    )

    frame = frame.dropna(subset=["timestamp", "value"])

    if frame.empty:
        return pd.DataFrame()

    hourly = (
        frame.set_index("timestamp")["value"]
        .resample("h")
        .mean()
    )

    if averaging_hours == 24:
        daily = hourly.resample("D").agg(
            concentration="mean",
            valid_hours="count",
        )

        daily = daily[daily["valid_hours"] >= 18]

    else:
        rolling = hourly.rolling(
            "8h",
            min_periods=6,
        ).mean()

        valid = rolling.dropna().to_frame("concentration")
        if valid.empty:
            return pd.DataFrame()

        valid["date"] = valid.index.floor("D")

        # Use the latest available valid 8-hour average per day.
        daily = (
            valid.groupby("date")
            .tail(1)
            .set_index("date")
        )

        daily["valid_hours"] = 6

    
    if daily.empty:
        return pd.DataFrame()

    # Normalize the aggregation index to a date column.
    daily = daily.reset_index()

    if "date" not in daily.columns:
        index_column = daily.columns[0]
        daily = daily.rename(columns={index_column: "date"})

    return daily


   
daily = daily.reset_index()

# The index can be named either "timestamp" or "date".
# Normalize it to "date" for the downstream AQI calculations.
if "date" not in daily.columns:
    index_column = daily.columns[0]
    daily = daily.rename(columns={index_column: "date"})

return daily



def build_cpcb_aqi(prepared):
    """Calculate pollutant sub-indices and eligible station AQI values.

    Returns:
        subindices: station/date/pollutant sub-index table
        overall: station/date AQI table, only when CPCB minimum
                 pollutant requirements are met
        excluded: records excluded due to unsupported units/pollutants
    """

    empty = pd.DataFrame()

    if prepared is None or prepared.empty:
        return empty, empty, empty

    data = prepared.copy()

    required = [
        "timestamp", "value", "pollutant", "unit", "sensor_id"
    ]

    missing = [column for column in required if column not in data.columns]
    if missing:
        raise ValueError(
            f"Prepared observations are missing columns: {missing}"
        )

    if "location_id" not in data.columns:
        data["location_id"] = data.get("station", "Unknown")

    if "station" not in data.columns:
        data["station"] = "Unknown station"

    if "city" not in data.columns:
        data["city"] = "Unknown"

    data["pollutant"] = (
        data["pollutant"].astype(str).str.strip().str.lower()
    )
    data["normalized_unit"] = data["unit"].apply(normalize_unit)

    supported_rows = []
    excluded_rows = []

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
                    f"Unit mismatch; CPCB breakpoint requires "
                    f"{expected_unit}"
                ),
            })
            continue

        supported_rows.append(row.to_dict())

    if not supported_rows:
        return (
            empty,
            empty,
            pd.DataFrame(excluded_rows).drop_duplicates(),
        )

    supported = pd.DataFrame(supported_rows)

    results = []

    metadata = ["location_id", "station", "city", "sensor_id"]

    for (sensor_id, pollutant), group in supported.groupby(
        ["sensor_id", "pollutant"]
    ):
        daily = _daily_sensor_averages(group, pollutant)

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
        return (
            subindices,
            empty,
            pd.DataFrame(excluded_rows).drop_duplicates(),
        )

    # Multiple sensors measuring the same pollutant at a station
    # are summarized before calculating station AQI.
    station_pollutants = (
        subindices.groupby(
            ["location_id", "station", "city", "date", "pollutant"],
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

    for (location_id, station, city, date), group in (
        station_pollutants.groupby(
            ["location_id", "station", "city", "date"],
            dropna=False,
        )
    ):
        pollutant_count = group["pollutant"].nunique()

        has_particulate = bool(
            group["pollutant"].isin(["pm25", "pm10"]).any()
        )

        eligible = pollutant_count >= 3 and has_particulate

        if eligible:
            aqi = int(group["sub_index"].max())
            category = get_aqi_category(aqi)
            dominant = group.loc[
                group["sub_index"].idxmax(), "pollutant"
            ]
            health_impact = HEALTH_IMPACTS[category]
        else:
            aqi = np.nan
            category = "Insufficient data"
            dominant = "Unavailable"
            health_impact = (
                "Overall AQI not calculated: at least three valid "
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
        if excluded_rows
        else empty
    )

    return subindices, overall, excluded
