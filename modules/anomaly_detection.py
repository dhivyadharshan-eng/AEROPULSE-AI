
"""
AEROPULSE AI — Phase 4D
Advanced Air Quality Anomaly Detection

Methods:
1. Interquartile Range (IQR)
2. Robust Z-Score
3. Isolation Forest

Works with the existing data_cleaning.py pipeline.
Does not modify the original database.
"""

import numpy as np
import pandas as pd

try:
    from sklearn.ensemble import IsolationForest
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False


MIN_GROUP_SIZE = 12
ISOLATION_MIN_SIZE = 30


def detect_anomalies(df):
    """
    Detect anomalies independently for each sensor and pollutant.

    Input:
        Cleaned OpenAQ DataFrame.

    Output:
        Original observations plus:
        anomaly
        anomaly_type
        iqr_anomaly
        robust_z_anomaly
        isolation_forest_anomaly
        robust_z_score
        severity
    """

    if df is None or df.empty:
        return pd.DataFrame()

    required_columns = [
        "timestamp",
        "value",
        "pollutant",
        "sensor_id",
    ]

    missing = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )

    data = df.copy().reset_index(drop=True)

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
            "timestamp",
            "value",
            "pollutant",
            "sensor_id",
        ]
    ).copy()

    data["pollutant"] = (
        data["pollutant"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    # Initialize result columns.
    data["anomaly"] = False
    data["anomaly_type"] = "Normal"

    data["iqr_anomaly"] = False
    data["robust_z_anomaly"] = False
    data["isolation_forest_anomaly"] = False

    data["robust_z_score"] = np.nan
    data["isolation_score"] = np.nan
    data["severity"] = "Normal"

    # Group by unit as well, when the column exists.
    group_columns = ["sensor_id", "pollutant"]

    if "unit" in data.columns:
        group_columns.append("unit")

    # Analyze each sensor/pollutant independently.
    for _, group in data.groupby(
        group_columns,
        dropna=False,
        sort=False,
    ):

        indices = group.index
        values = group["value"].astype(float)

        if len(group) < MIN_GROUP_SIZE:
            continue

        # ------------------------------------------
        # 1. IQR DETECTION
        # ------------------------------------------

        q1 = values.quantile(0.25)
        q3 = values.quantile(0.75)

        iqr = q3 - q1

        lower_bound = q1 - (1.5 * iqr)
        upper_bound = q3 + (1.5 * iqr)

        iqr_flags = (
            (values < lower_bound)
            | (values > upper_bound)
        )

        data.loc[
            indices,
            "iqr_anomaly",
        ] = iqr_flags.to_numpy()

        # ------------------------------------------
        # 2. ROBUST Z-SCORE
        # ------------------------------------------

        median = values.median()

        mad = (
            values - median
        ).abs().median()

        if mad > 0:

            robust_z = (
                0.6745 * (values - median) / mad
            )

        elif iqr > 0:

            robust_z = (
                (values - median) / (iqr / 1.349)
            )

        else:

            robust_z = pd.Series(
                0.0,
                index=values.index,
            )

        robust_flags = robust_z.abs() >= 3.5

        data.loc[
            indices,
            "robust_z_score",
        ] = robust_z.to_numpy()

        data.loc[
            indices,
            "robust_z_anomaly",
        ] = robust_flags.to_numpy()

        # ------------------------------------------
        # 3. ISOLATION FOREST
        # ------------------------------------------

        if (
            SKLEARN_AVAILABLE
            and len(group) >= ISOLATION_MIN_SIZE
            and values.nunique() > 1
        ):

            model = IsolationForest(
                n_estimators=100,
                contamination=0.03,
                random_state=42,
            )

            model_values = values.to_numpy().reshape(
                -1, 1
            )

            predictions = model.fit_predict(
                model_values
            )

            scores = -model.decision_function(
                model_values
            )

            data.loc[
                indices,
                "isolation_forest_anomaly",
            ] = predictions == -1

            data.loc[
                indices,
                "isolation_score",
            ] = scores

    # ------------------------------------------
    # 4. COMBINE DETECTION METHODS
    # ------------------------------------------

    data["anomaly"] = (
        data["iqr_anomaly"]
        | data["robust_z_anomaly"]
        | data["isolation_forest_anomaly"]
    )

    def get_detection_type(row):

        methods = []

        if row["iqr_anomaly"]:
            methods.append("IQR")

        if row["robust_z_anomaly"]:
            methods.append("Robust Z-Score")

        if row["isolation_forest_anomaly"]:
            methods.append("Isolation Forest")

        return ", ".join(methods) if methods else "Normal"

    data["anomaly_type"] = data.apply(
        get_detection_type,
        axis=1,
    )

    # ------------------------------------------
    # 5. SEVERITY CLASSIFICATION
    # ------------------------------------------

    def get_severity(row):

        if not row["anomaly"]:
            return "Normal"

        z_score = row["robust_z_score"]

        if pd.notna(z_score) and abs(z_score) >= 5:
            return "High"

        if pd.notna(z_score) and abs(z_score) >= 3.5:
            return "Medium"

        return "Low"

    data["severity"] = data.apply(
        get_severity,
        axis=1,
    )

    # Preserve the original observation order.
    return data.sort_values(
        "timestamp"
    ).reset_index(drop=True)


def get_anomaly_summary(anomalies):
    """Generate a pollutant-wise anomaly summary."""

    if anomalies is None or anomalies.empty:
        return pd.DataFrame()

    summary = (
        anomalies.groupby(
            "pollutant",
            dropna=False,
        )
        .agg(
            total_observations=("value", "size"),
            anomaly_count=("anomaly", "sum"),
            sensors=("sensor_id", "nunique"),
        )
        .reset_index()
    )

    summary["anomaly_percentage"] = (
        100
        * summary["anomaly_count"]
        / summary["total_observations"].clip(lower=1)
    ).round(2)

    return summary.sort_values(
        "anomaly_count",
        ascending=False,
    ).reset_index(drop=True)
