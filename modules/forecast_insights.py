

"""Phase 10C: explainable context and empirical reliability for forecasts.

This module enriches existing forecasts without retraining models or
reading/writing the database. Reliability labels are heuristics, not
probabilities or calibrated confidence scores.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FORECAST_COLUMNS = {
    "sensor_id", "pollutant", "unit", "forecast_date",
    "predicted_value", "lower_90", "upper_90",
}

EVALUATION_COLUMNS = {
    "sensor_id", "pollutant", "unit", "training_days",
    "test_days", "MAE", "RMSE", "persistence_MAE",
    "beats_persistence",
}

OBSERVATION_COLUMNS = {
    "sensor_id", "pollutant", "unit", "timestamp", "value",
}

KEYS = ["sensor_id", "pollutant", "unit"]


def _empty(message: str) -> dict:
    return {
        "forecasts": pd.DataFrame(),
        "message": message,
    }


def build_forecast_insights(
    forecasts: pd.DataFrame,
    evaluation: pd.DataFrame,
    observations: pd.DataFrame,
) -> dict:
    """Add recent-history context, interval width and reliability labels.

    Recent and preceding baselines use up to seven observed daily means
    each. Missing calendar days are not interpolated.
    """

    if forecasts is None or forecasts.empty:
        return _empty("No forecast rows are available to explain.")

    if evaluation is None or evaluation.empty:
        return _empty("No chronological holdout evaluation is available.")

    if observations is None or observations.empty:
        return _empty("No source observations are available for context.")

    missing_forecasts = FORECAST_COLUMNS - set(forecasts.columns)
    missing_evaluation = EVALUATION_COLUMNS - set(evaluation.columns)
    missing_observations = OBSERVATION_COLUMNS - set(observations.columns)

    if missing_forecasts:
        raise ValueError(
            f"Forecasts missing columns: {sorted(missing_forecasts)}"
        )

    if missing_evaluation:
        raise ValueError(
            f"Evaluation missing columns: {sorted(missing_evaluation)}"
        )

    if missing_observations:
        raise ValueError(
            f"Observations missing columns: {sorted(missing_observations)}"
        )

    fc = forecasts.copy()
    ev = evaluation.copy()
    obs = observations.copy()

    for frame in (fc, ev, obs):
        frame["pollutant"] = (
            frame["pollutant"].astype(str).str.strip().str.lower()
        )
        frame["unit"] = (
            frame["unit"].fillna("unknown").astype(str).str.strip()
        )

    fc["forecast_date"] = pd.to_datetime(
        fc["forecast_date"], errors="coerce", utc=True
    )

    for column in ("predicted_value", "lower_90", "upper_90"):
        fc[column] = pd.to_numeric(fc[column], errors="coerce")

    fc = fc.replace([np.inf, -np.inf], np.nan).dropna(
        subset=[
            "forecast_date",
            "predicted_value",
            "lower_90",
            "upper_90",
        ]
    )

    if fc.empty:
        return _empty(
            "Forecast rows do not contain valid dates and numeric ranges."
        )

    for column in (
        "training_days", "test_days", "MAE", "RMSE", "persistence_MAE"
    ):
        ev[column] = pd.to_numeric(ev[column], errors="coerce")

    ev["beats_persistence"] = (
        ev["beats_persistence"].fillna(False).astype(bool)
    )

    ev = ev.drop_duplicates(KEYS, keep="last")

    obs["timestamp"] = pd.to_datetime(
        obs["timestamp"], errors="coerce", utc=True
    )
    obs["value"] = pd.to_numeric(obs["value"], errors="coerce")

    obs = obs.replace([np.inf, -np.inf], np.nan).dropna(
        subset=KEYS + ["timestamp", "value"]
    )
    obs = obs[obs["value"] >= 0]

    # Build context from observed daily averages only.
    context_rows = []

    for keys, group in obs.groupby(KEYS, dropna=False):
        daily = (
            group.set_index("timestamp")["value"]
            .resample("D")
            .mean()
            .dropna()
            .sort_index()
        )

        recent = daily.tail(7)
        previous = daily.iloc[
            max(0, len(daily) - 14):max(0, len(daily) - 7)
        ]

        recent_mean = (
            float(recent.mean()) if not recent.empty else np.nan
        )
        previous_mean = (
            float(previous.mean()) if not previous.empty else np.nan
        )

        recent_change = np.nan

        if (
            len(recent) >= 3
            and len(previous) >= 3
            and previous_mean != 0
        ):
            recent_change = (
                (recent_mean - previous_mean)
                / abs(previous_mean)
                * 100.0
            )

        recent_cv = np.nan

        if len(recent) >= 2 and recent_mean != 0:
            recent_cv = (
                float(recent.std(ddof=0))
                / abs(recent_mean)
                * 100.0
            )

        context_rows.append({
            **dict(zip(KEYS, keys)),
            "recent_7_observed_day_mean": recent_mean,
            "preceding_7_observed_day_mean": previous_mean,
            "recent_change_percent": recent_change,
            "recent_variability_cv_percent": recent_cv,
            "recent_observed_days": int(len(recent)),
            "preceding_observed_days": int(len(previous)),
        })

    context = pd.DataFrame(context_rows)

    result = fc.merge(
        ev,
        on=KEYS,
        how="left",
        validate="many_to_one",
    )

    if not context.empty:
        result = result.merge(
            context,
            on=KEYS,
            how="left",
            validate="many_to_one",
        )
    else:
        for column in (
            "recent_7_observed_day_mean",
            "preceding_7_observed_day_mean",
            "recent_change_percent",
            "recent_variability_cv_percent",
            "recent_observed_days",
            "preceding_observed_days",
        ):
            result[column] = np.nan

    # Width of the existing empirical holdout-error range.
    result["empirical_range_width"] = (
        result["upper_90"] - result["lower_90"]
    )

    denominator = result["predicted_value"].abs().replace(0, np.nan)

    result["empirical_range_width_percent"] = (
        result["empirical_range_width"] / denominator * 100.0
    )

    def reliability(row):
        training = row.get("training_days", np.nan)
        testing = row.get("test_days", np.nan)
        beats = row.get("beats_persistence", False)
        width = row.get("empirical_range_width_percent", np.nan)

        if (
            pd.isna(training)
            or pd.isna(testing)
            or pd.isna(width)
        ):
            return "Not assessed"

        if (
            bool(beats)
            and training >= 60
            and testing >= 8
            and width <= 50
        ):
            return "Higher historical reliability"

        if (
            bool(beats)
            and training >= 45
            and testing >= 5
            and width <= 100
        ):
            return "Moderate historical reliability"

        return "Lower historical reliability"

    result["historical_reliability"] = result.apply(
        reliability, axis=1
    )

    def direction(row):
        baseline = row.get("recent_7_observed_day_mean", np.nan)
        predicted = row.get("predicted_value", np.nan)

        if pd.isna(baseline) or baseline == 0 or pd.isna(predicted):
            return "Insufficient recent baseline"

        change = (predicted - baseline) / abs(baseline) * 100.0

        if change >= 10:
            return "Above recent baseline"

        if change <= -10:
            return "Below recent baseline"

        return "Near recent baseline"

    result["forecast_vs_recent_baseline"] = result.apply(
        direction, axis=1
    )

    def explanation(row):
        parts = []

        change = row.get("recent_change_percent", np.nan)

        if pd.notna(change):
            if change >= 5:
                parts.append(
                    f"Recent observed daily mean rose {change:.1f}% "
                    "versus the preceding observed days"
                )
            elif change <= -5:
                parts.append(
                    f"Recent observed daily mean fell {abs(change):.1f}% "
                    "versus the preceding observed days"
                )
            else:
                parts.append(
                    "Recent observed daily mean was broadly stable "
                    "versus the preceding observed days"
                )
        else:
            parts.append(
                "There are not enough observed days to compare "
                "recent and preceding baselines"
            )

        variability = row.get(
            "recent_variability_cv_percent", np.nan
        )

        if pd.notna(variability):
            parts.append(
                f"Recent daily variability was {variability:.1f}% "
                "of the recent mean"
            )

        beats = row.get("beats_persistence", None)

        if pd.notna(beats):
            if bool(beats):
                parts.append(
                    "The model outperformed the persistence baseline "
                    "on chronological holdout data"
                )
            else:
                parts.append(
                    "The model did not outperform the persistence "
                    "baseline on chronological holdout data"
                )

        width = row.get("empirical_range_width", np.nan)

        if pd.notna(width):
            parts.append(
                f"The displayed empirical range spans "
                f"{width:.2f} {row.get('unit', '')}"
            )

        return "; ".join(parts) + "."

    result["explanation"] = result.apply(explanation, axis=1)

    result = result.sort_values(
        ["sensor_id", "forecast_date"]
    ).reset_index(drop=True)

    return {
        "forecasts": result,
        "message": (
            "Reliability labels are transparent heuristics based on "
            "historical holdout performance and empirical range width. "
            "They are not probabilities or calibrated confidence scores."
        ),
    }
