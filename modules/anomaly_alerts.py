
"""AEROPULSE AI — Phase 5A
Persistent anomaly alert management.
"""

import hashlib

import pandas as pd

from database.db import connect


ALERT_STATUSES = (
    "Open",
    "Acknowledged",
    "Resolved",
)


def initialize_alert_table():
    """Create the alert table and indexes if required."""

    with connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS openaq_anomaly_alerts (
                alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                fingerprint TEXT NOT NULL UNIQUE,
                sensor_id INTEGER NOT NULL,
                station TEXT,
                pollutant TEXT NOT NULL,
                measurement REAL NOT NULL,
                unit TEXT,
                severity TEXT NOT NULL,
                anomaly_type TEXT,
                robust_z_score REAL,
                observation_timestamp TEXT NOT NULL,
                detected_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Open',
                updated_at TEXT NOT NULL
            )
        """)

        con.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_openaq_alert_status
            ON openaq_anomaly_alerts(status)
        """)

        con.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_openaq_alert_timestamp
            ON openaq_anomaly_alerts(observation_timestamp)
        """)


def _fingerprint(row):
    """Generate a stable ID for one observation and its detection."""

    identity = "|".join([
        str(row["sensor_id"]),
        str(row["pollutant"]),
        str(row["timestamp"]),
        str(row["unit"]),
    ])

    return hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()


def sync_anomaly_alerts(anomalies):
    """
    Insert newly detected anomalies.

    Existing alerts retain their current status.
    Duplicate observations do not create duplicate alerts.
    """

    initialize_alert_table()

    if anomalies is None or anomalies.empty:
        return {
            "detected": 0,
            "inserted": 0,
            "duplicates": 0,
        }

    required = {
        "sensor_id",
        "station",
        "pollutant",
        "value",
        "timestamp",
        "anomaly",
        "severity",
        "anomaly_type",
        "unit",
    }

    missing = required - set(anomalies.columns)

    if missing:
        raise ValueError(
            f"Missing anomaly columns: {sorted(missing)}"
        )

    data = anomalies.copy()

    data["timestamp"] = pd.to_datetime(
        data["timestamp"],
        utc=True,
        errors="coerce",
    )

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce",
    )

    data["robust_z_score"] = pd.to_numeric(
        data.get(
            "robust_z_score",
            pd.Series(float("nan"), index=data.index),
        ),
        errors="coerce",
    )

    data = data[
        data["anomaly"].fillna(False).astype(bool)
    ].copy()

    data = data.dropna(
        subset=[
            "sensor_id",
            "pollutant",
            "value",
            "timestamp",
        ]
    )

    if data.empty:
        return {
            "detected": 0,
            "inserted": 0,
            "duplicates": 0,
        }

    now = pd.Timestamp.now(tz="UTC").isoformat()

    records = []

    for _, row in data.iterrows():

        unit = (
            str(row["unit"])
            if pd.notna(row["unit"])
            else "unknown"
        )

        record = {
            "fingerprint": _fingerprint({
                "sensor_id": row["sensor_id"],
                "pollutant": row["pollutant"],
                "timestamp": row["timestamp"].isoformat(),
                "unit": unit,
            }),
            "sensor_id": int(row["sensor_id"]),
            "station": (
                str(row["station"])
                if pd.notna(row["station"])
                else "Unknown"
            ),
            "pollutant": str(row["pollutant"]),
            "measurement": float(row["value"]),
            "unit": unit,
            "severity": str(row["severity"]),
            "anomaly_type": str(row["anomaly_type"]),
            "robust_z_score": (
                float(row["robust_z_score"])
                if pd.notna(row["robust_z_score"])
                else None
            ),
            "observation_timestamp": (
                row["timestamp"].isoformat()
            ),
            "detected_at": now,
            "updated_at": now,
        }

        records.append(record)

    with connect() as con:

        before = con.total_changes

        con.executemany("""
            INSERT OR IGNORE INTO openaq_anomaly_alerts (
                fingerprint,
                sensor_id,
                station,
                pollutant,
                measurement,
                unit,
                severity,
                anomaly_type,
                robust_z_score,
                observation_timestamp,
                detected_at,
                updated_at
            )
            VALUES (
                :fingerprint,
                :sensor_id,
                :station,
                :pollutant,
                :measurement,
                :unit,
                :severity,
                :anomaly_type,
                :robust_z_score,
                :observation_timestamp,
                :detected_at,
                :updated_at
            )
        """, records)

        inserted = con.total_changes - before

    return {
        "detected": len(records),
        "inserted": inserted,
        "duplicates": len(records) - inserted,
    }


def load_alerts(status=None, limit=5000):
    """Load stored alerts with optional status filtering."""

    initialize_alert_table()

    limit = max(1, min(int(limit), 20000))

    query = """
        SELECT
            alert_id,
            station,
            sensor_id,
            pollutant,
            measurement,
            unit,
            severity,
            anomaly_type,
            robust_z_score,
            observation_timestamp,
            detected_at,
            status,
            updated_at
        FROM openaq_anomaly_alerts
    """

    params = []

    if status and status != "All":
        if status not in ALERT_STATUSES:
            raise ValueError("Invalid alert status.")

        query += " WHERE status = ?"
        params.append(status)

    query += """
        ORDER BY
            CASE severity
                WHEN 'High' THEN 1
                WHEN 'Medium' THEN 2
                WHEN 'Low' THEN 3
                ELSE 4
            END,
            observation_timestamp DESC
        LIMIT ?
    """

    params.append(limit)

    with connect() as con:
        return pd.read_sql_query(
            query,
            con,
            params=params,
        )


def update_alert_status(alert_id, status):
    """Update the lifecycle status of an existing alert."""

    if status not in ALERT_STATUSES:
        raise ValueError("Invalid alert status.")

    initialize_alert_table()

    with connect() as con:

        cursor = con.execute("""
            UPDATE openaq_anomaly_alerts
            SET
                status = ?,
                updated_at = ?
            WHERE alert_id = ?
        """, (
            status,
            pd.Timestamp.now(tz="UTC").isoformat(),
            int(alert_id),
        ))

        if cursor.rowcount == 0:
            raise ValueError("Alert not found.")

    return True


def get_alert_statistics():
    """Return persistent alert statistics."""

    initialize_alert_table()

    with connect() as con:

        result = pd.read_sql_query("""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'Open'
                    THEN 1 ELSE 0 END) AS open_alerts,
                SUM(CASE WHEN status = 'Acknowledged'
                    THEN 1 ELSE 0 END) AS acknowledged,
                SUM(CASE WHEN status = 'Resolved'
                    THEN 1 ELSE 0 END) AS resolved,
                SUM(CASE WHEN severity = 'High'
                    AND status != 'Resolved'
                    THEN 1 ELSE 0 END) AS active_high
            FROM openaq_anomaly_alerts
        """, con)

    return result.iloc[0].fillna(0).to_dict()
