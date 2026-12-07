

import numpy as np
import pandas as pd


PARAMETER_LIMITS = {

    "pm25": (0, 2000),

    "pm10": (0, 3000),

    "no2": (0, 2000),

    "so2": (0, 2000),

    "o3": (0, 2000),

    "co": (0, 100000)

}


def validate_openaq_data(df):

    if df.empty:

        return df.copy(), {
            "total": 0,
            "valid": 0,
            "invalid": 0,
            "missing": 0
        }

    data = df.copy()

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce"
    )

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        errors="coerce",
        utc=True
    )

    data["pollutant"] = (
        data["pollutant"]
        .astype(str)
        .str.lower()
        .str.strip()
    )

    invalid = (
        data["value"].isna()
        | data["timestamp"].isna()
        | data["sensor_id"].isna()
        | data["location_id"].isna()
        | ~np.isfinite(data["value"].fillna(0))
    )

    for parameter, limits in PARAMETER_LIMITS.items():

        lower, upper = limits

        mask = data["pollutant"] == parameter

        invalid |= (
            mask
            & (
                (data["value"] < lower)
                | (data["value"] > upper)
            )
        )

    valid = data.loc[~invalid].copy()

    report = {

        "total": len(data),

        "valid": len(valid),

        "invalid": int(invalid.sum()),

        "missing": int(data.isna().sum().sum()),

        "valid_percentage": (
            round(len(valid) / len(data) * 100, 2)
            if len(data)
            else 0
        )

    }

    return valid, report


def validate_historical_data(df):

    if df.empty:
        return df.copy(), {"total": 0, "valid": 0}

    data = df.copy()

    if "pm25" in data.columns:

        data["pm25"] = pd.to_numeric(
            data["pm25"],
            errors="coerce"
        )

    invalid = data["timestamp"].isna()

    if "pm25" in data.columns:
        invalid |= data["pm25"].isna() | (data["pm25"] < 0)

    valid = data.loc[~invalid].copy()

    return valid, {
        "total": len(data),
        "valid": len(valid),
        "invalid": int(invalid.sum())
    }
