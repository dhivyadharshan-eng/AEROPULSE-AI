
"""
AEROPULSE AI — Phase 5B
Temporal Pollution Spike Detection.
"""

import numpy as np
import pandas as pd


DEFAULT_WINDOW = 24
DEFAULT_MIN_PERIODS = 12
DEFAULT_INCREASE_PERCENT = 50.0
DEFAULT_ROBUST_Z_THRESHOLD = 3.5


def detect_temporal_spikes(
    df,
    window=DEFAULT_WINDOW,
    min_periods=DEFAULT_MIN_PERIODS,
    min_increase_pct=DEFAULT_INCREASE_PERCENT,
    robust_z_threshold=DEFAULT_ROBUST_Z_THRESHOLD,
):
    
    if df is None or df.empty:
        return pd.DataFrame()

    required = {
        "sensor_id",
        "pollutant",
        "timestamp",
        "value",
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    if window < 2:
        raise ValueError("Window must be at least 2.")

    if min_periods < 2 or min_periods > window:
        raise ValueError(
            "min_periods must be between 2 and window."
        )

    data = df.copy()

    if "unit" not in data.columns:
        data["unit"] = "unknown"

    data["unit"] = (
        data["unit"]
        .fillna("unknown")
        .astype(str)
        .str.strip()
    )

    data["pollutant"] = (
        data["pollutant"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        errors="coerce",
        utc=True,
    )

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce",
    )

    data = data.replace(
        [np.inf, -np.inf],
        np.nan,
    )

    data = data.dropna(
        subset=[
            "sensor_id",
            "pollutant",
            "timestamp",
            "value",
        ]
    ).reset_index(drop=True)

    if data.empty:
        return data

    # Output columns.
    data["baseline_median"] = np.nan
    data["baseline_mad"] = np.nan
    data["percentage_increase"] = np.nan
    data["temporal_robust_z"] = np.nan

    data["temporal_spike"] = False
    data["spike_severity"] = "Normal"
    data["spike_reason"] = ""

    # Never compare different sensors, pollutants, or units.
    group_columns = [
        "sensor_id",
        "pollutant",
        "unit",
    ]

    for _, group in data.groupby(
        group_columns,
        dropna=False,
        sort=False,
    ):

        ordered = group.sort_values("timestamp")

        values = ordered["value"].to_numpy(dtype=float)
        indices = ordered.index.to_list()

        for position, row_index in enumerate(indices):

            # Only previous observations are used.
            start = max(0, position - window)

            history = values[start:position]
            history = history[np.isfinite(history)]

            if len(history) < min_periods:
                continue

            current_value = values[position]

            # Historical median baseline.
            baseline = float(np.median(history))

            # Median Absolute Deviation.
            absolute_deviations = np.abs(
                history - baseline
            )

            mad = float(
                np.median(absolute_deviations)
            )

            # Robust scale with an IQR fallback.
            if mad > 0:

                scale = 1.4826 * mad

            else:

                q1, q3 = np.percentile(
                    history,
                    [25, 75],
                )

                scale = float(
                    (q3 - q1) / 1.349
                )

            difference = current_value - baseline

            # Percentage increase.
            if baseline != 0:

                percentage = (
                    difference / abs(baseline)
                ) * 100.0

            else:

                # Percentage change from zero is undefined.
                percentage = np.nan

            # Robust deviation.
            if scale > 0:

                robust_z = difference / scale

            elif difference > 0:

                # A rise above a perfectly flat baseline.
                robust_z = 999.0

            else:

                robust_z = 0.0

            # Both a percentage increase and a robust deviation
            # are required to identify a spike.
            percentage_condition = (
                (
                    pd.notna(percentage)
                    and percentage >= min_increase_pct
                )
                or (
                    baseline == 0
                    and current_value > baseline
                )
            )

            deviation_condition = (
                robust_z >= robust_z_threshold
            )

            is_spike = (
                percentage_condition
                and deviation_condition
            )

            # Store baseline and detection results.
            data.loc[row_index, "baseline_median"] = baseline
            data.loc[row_index, "baseline_mad"] = mad

            data.loc[
                row_index,
                "percentage_increase",
            ] = percentage

            data.loc[
                row_index,
                "temporal_robust_z",
            ] = robust_z

            data.loc[
                row_index,
                "temporal_spike",
            ] = is_spike

            if not is_spike:
                continue

            # Severity classification.
            if (
                robust_z >= 5.0
                or (
                    pd.notna(percentage)
                    and percentage >= 100.0
                )
            ):

                severity = "High"

            elif (
                robust_z >= 4.5
                or (
                    pd.notna(percentage)
                    and percentage >= 75.0
                )
            ):

                severity = "Medium"

            else:

                severity = "Low"

            data.loc[
                row_index,
                "spike_severity",
            ] = severity

            if pd.notna(percentage):

                reason = (
                    f"{percentage:.1f}% above the previous "
                    f"median; robust deviation {robust_z:.2f}."
                )

            else:

                reason = (
                    "Increase from a zero baseline; "
                    f"robust deviation {robust_z:.2f}."
                )

            data.loc[
                row_index,
                "spike_reason",
            ] = reason

    return data.sort_values(
        "timestamp"
    ).reset_index(drop=True)
