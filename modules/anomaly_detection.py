
import pandas as pd

from sklearn.ensemble import IsolationForest


def detect_anomalies(df):

    if df.empty:
        return pd.DataFrame()

    data = df.copy()

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce"
    )

    data = data.dropna(
        subset=["value"]
    )

    results = []

    for parameter, group in data.groupby("pollutant"):

        if len(group) < 20:
            continue

        model = IsolationForest(
            n_estimators=200,
            contamination=0.05,
            random_state=42
        )

        group = group.copy()

        group["anomaly_score"] = model.fit_predict(
            group[["value"]]
        )

        group["anomaly"] = (
            group["anomaly_score"] == -1
        )

        group["anomaly_type"] = group["anomaly"].map(
            {
                True: "Unusual measurement",
                False: "Normal measurement"
            }
        )

        results.append(group)

    if not results:
        return pd.DataFrame()

    return pd.concat(
        results,
        ignore_index=True
    )
