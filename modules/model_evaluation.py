
"""
Features:
1. Model comparison
2. MAE, MSE, RMSE and R2
3. Best model identification
4. Actual vs predicted comparison
5. Residual analysis
6. CSV-ready evaluation results
"""

import numpy as np
import pandas as pd


# --------------------------------------------------
# 1. CALCULATE MODEL METRICS
# --------------------------------------------------

def calculate_metrics(actual, predicted):
    """Calculate regression evaluation metrics."""

    actual = np.asarray(actual, dtype=float).reshape(-1)
    predicted = np.asarray(predicted, dtype=float).reshape(-1)

    if len(actual) != len(predicted):
        raise ValueError(
            "Actual and predicted lengths differ."
        )

    valid = (
        np.isfinite(actual)
        & np.isfinite(predicted)
    )

    actual = actual[valid]
    predicted = predicted[valid]

    if len(actual) < 2:
        raise ValueError(
            "At least two valid observations are required."
        )

    errors = actual - predicted

    mse = float(np.mean(errors ** 2))

    denominator = np.sum(
        (actual - actual.mean()) ** 2
    )

    r2 = (
        float(1 - np.sum(errors ** 2) / denominator)
        if denominator > 0
        else np.nan
    )

    return {
        "mae": float(np.mean(np.abs(errors))),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": r2,
    }


# --------------------------------------------------
# 2. COMPARE FORECASTING MODELS
# --------------------------------------------------

def compare_models(results):
    """
    Compare forecasting models.

    Supports both uppercase and lowercase metric keys.

    Example:
    {
        "Random Forest": {
            "MAE": 2.5,
            "RMSE": 3.4,
            "R2": 0.85
        }
    }
    """

    if not results:
        return pd.DataFrame()

    rows = []

    for name, result in results.items():

        mae = result.get(
            "MAE",
            result.get("mae", np.nan)
        )

        mse = result.get(
            "MSE",
            result.get("mse", np.nan)
        )

        rmse = result.get(
            "RMSE",
            result.get("rmse", np.nan)
        )

        r2 = result.get(
            "R2",
            result.get("r2", np.nan)
        )

        rows.append({
            "Model": name,
            "MAE": mae,
            "MSE": mse,
            "RMSE": rmse,
            "R2": r2,
        })

    comparison = pd.DataFrame(rows)

    metric_columns = [
        "MAE",
        "MSE",
        "RMSE",
        "R2",
    ]

    for column in metric_columns:
        comparison[column] = pd.to_numeric(
            comparison[column],
            errors="coerce",
        )

    return comparison.sort_values(
        "RMSE",
        ascending=True,
        na_position="last",
    ).reset_index(drop=True)


# --------------------------------------------------
# 3. IDENTIFY BEST MODEL
# --------------------------------------------------

def get_best_model(comparison):
    """Identify the model with the lowest valid RMSE."""

    if comparison is None or comparison.empty:
        return None

    if "RMSE" not in comparison.columns:
        return None

    valid = comparison.dropna(
        subset=["RMSE"]
    )

    if valid.empty:
        return None

    return valid.iloc[0]["Model"]


# --------------------------------------------------
# 4. ACTUAL VS PREDICTED COMPARISON
# --------------------------------------------------

def build_prediction_comparison(
    actual,
    predicted,
    timestamps=None,
):
    """Create actual-versus-predicted comparison data."""

    actual = np.asarray(
        actual,
        dtype=float,
    ).reshape(-1)

    predicted = np.asarray(
        predicted,
        dtype=float,
    ).reshape(-1)

    if len(actual) != len(predicted):
        raise ValueError(
            "Actual and predicted lengths differ."
        )

    if timestamps is not None:
        if len(timestamps) != len(actual):
            raise ValueError(
                "Timestamp length does not match predictions."
            )

    result = pd.DataFrame({
        "Actual": actual,
        "Predicted": predicted,
    })

    if timestamps is not None:
        result.insert(
            0,
            "Timestamp",
            timestamps,
        )

    result["Error"] = (
        result["Actual"] - result["Predicted"]
    )

    result["Absolute Error"] = (
        result["Error"].abs()
    )

    return result.replace(
        [np.inf, -np.inf],
        np.nan,
    ).dropna(
        subset=["Actual", "Predicted"]
    ).reset_index(drop=True)


# --------------------------------------------------
# 5. RESIDUAL ANALYSIS
# --------------------------------------------------

def build_residual_summary(comparison):
    """Generate residual metrics for each model."""

    if comparison is None or comparison.empty:
        return pd.DataFrame()

    if "Actual" not in comparison.columns:
        raise ValueError(
            "Comparison must contain an Actual column."
        )

    rows = []

    for model_name in comparison.columns:

        if model_name in [
            "Actual",
            "Timestamp",
            "Test Sample",
        ]:
            continue

        actual = pd.to_numeric(
            comparison["Actual"],
            errors="coerce",
        )

        predicted = pd.to_numeric(
            comparison[model_name],
            errors="coerce",
        )

        valid = (
            actual.notna()
            & predicted.notna()
            & np.isfinite(actual)
            & np.isfinite(predicted)
        )

        if valid.sum() < 2:
            continue

        metrics = calculate_metrics(
            actual[valid],
            predicted[valid],
        )

        error = (
            actual[valid] - predicted[valid]
        )

        rows.append({
            "Model": model_name,
            "MAE": metrics["mae"],
            "RMSE": metrics["rmse"],
            "R2": metrics["r2"],
            "Mean Error": float(error.mean()),
            "Maximum Error": float(error.abs().max()),
        })

    return pd.DataFrame(rows)


# --------------------------------------------------
# 6. COMPLETE EVALUATION REPORT
# --------------------------------------------------

def build_evaluation_report(results):
    """Create a consolidated model evaluation report."""

    comparison = compare_models(results)

    if comparison.empty:
        return {
            "comparison": pd.DataFrame(),
            "best_model": None,
        }

    return {
        "comparison": comparison,
        "best_model": get_best_model(comparison),
    }
