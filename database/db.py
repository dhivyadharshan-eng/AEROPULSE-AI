
"""AEROPULSE AI - Central SQLite database operations."""

import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from config import DB_PATH as CONFIG_DB_PATH
from config import ROOT


# Keep DB_PATH at module level so tests can replace it.
DB_PATH = CONFIG_DB_PATH


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def _timestamp(value):
    """Convert a timestamp to a consistent UTC ISO string."""
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed.isoformat()


def _value(value):
    """Convert pandas missing values into SQLite-compatible values."""
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return _timestamp(value)
    return value
    
@contextmanager
def connect():
    """Open a database connection with safe commit/rollback handling."""
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        str(path),
        timeout=60,
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 60000")

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

def _ensure_column(connection, table, column, definition):
    """Add a column if it does not already exist."""

    existing = {
        row["name"]
        for row in connection.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()
    }

    if column not in existing:
        connection.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )
        
def _execute_schema(connection, schema):
    """Execute schema statements without executescript's implicit commit."""
    statement = ""

    for line in schema.splitlines():
        statement += line + "\n"

        if sqlite3.complete_statement(statement):
            sql = statement.strip()
            statement = ""

            if sql:
                connection.execute(sql)

    # Ignore a trailing comment or whitespace, but reject incomplete SQL.
    remaining = [
        line.strip()
        for line in statement.splitlines()
        if line.strip() and not line.strip().startswith("--")
    ]

    if remaining:
        raise ValueError(
            "Incomplete SQL statement found in database/schema.sql"
        )

def init_db():
    """Initialize the database schema once using a versioned migration."""
    schema_path = Path(ROOT) / "database" / "schema.sql"

    with connect() as connection:

        # Avoid repeatedly executing schema creation statements.
        current_version = connection.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        if current_version >= 1:
            return True

        # Serialize first-time initialization across connections.
        connection.execute("BEGIN IMMEDIATE")

        # Another connection may have initialized the database first.
        current_version = connection.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        if current_version >= 1:
            return True

        schema = schema_path.read_text(encoding="utf-8")
        _execute_schema(connection, schema)

        # Support older database versions.
        _ensure_column(
            connection,
            "historical_readings",
            "upload_id",
            "TEXT",
        )

        # Recover previously uploaded historical records.
        legacy = connection.execute(
            """
            SELECT COUNT(*)
            FROM historical_readings
            WHERE source = 'user-uploaded historical CSV'
              AND upload_id IS NULL
            """
        ).fetchone()[0]

        if legacy:
            upload_id = str(uuid.uuid4())

            connection.execute(
                """
                INSERT INTO upload_batches (
                    upload_id,
                    filename,
                    imported_at,
                    record_count
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    upload_id,
                    "Previously uploaded data (recovered)",
                    _utc_now(),
                    legacy,
                ),
            )

            connection.execute(
                """
                UPDATE historical_readings
                SET upload_id = ?
                WHERE source = 'user-uploaded historical CSV'
                  AND upload_id IS NULL
                """,
                (upload_id,),
            )

        # Mark the database schema as initialized.
        connection.execute("PRAGMA user_version = 1")

    return True


def _save_historical_rows(frame, upload_id=None):
    """Insert historical rows and return the number newly stored."""
    if frame is None or frame.empty:
        return 0

    required = {"station", "timestamp", "pm25"}
    missing = required - set(frame.columns)

    if missing:
        raise ValueError(
            f"Historical data is missing columns: {sorted(missing)}"
        )

    data = frame.copy()
    inserted = 0

    with connect() as connection:
        for _, row in data.iterrows():
            station = _value(row.get("station"))
            timestamp = _timestamp(row.get("timestamp"))
            pm25 = _value(row.get("pm25"))

            if station is None or timestamp is None or pm25 is None:
                continue

            station = str(station).strip()
            if not station:
                continue

            source = _value(row.get("source")) or "historical"

            connection.execute(
                """
                INSERT OR IGNORE INTO monitoring_stations (
                    station_id,
                    station_name,
                    city,
                    latitude,
                    longitude,
                    data_source
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    station,
                    station,
                    None,
                    _value(row.get("latitude")),
                    _value(row.get("longitude")),
                    str(source),
                ),
            )

            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO historical_readings (
                    station_id,
                    timestamp,
                    pm25,
                    pm10,
                    temperature,
                    humidity,
                    source,
                    latitude,
                    longitude,
                    upload_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    station,
                    timestamp,
                    float(pm25),
                    _value(row.get("pm10")),
                    _value(row.get("temperature")),
                    _value(row.get("humidity")),
                    str(source),
                    _value(row.get("latitude")),
                    _value(row.get("longitude")),
                    upload_id,
                ),
            )

            inserted += cursor.rowcount

    return inserted


def save_historical(frame):
    """Save historical observations without creating an upload batch."""
    init_db()
    return _save_historical_rows(frame)


def load_historical():
    """Load historical observations as a pandas DataFrame."""
    init_db()

    with connect() as connection:
        return pd.read_sql_query(
            """
            SELECT
                reading_id,
                station_id AS station,
                timestamp,
                pm25,
                pm10,
                temperature,
                humidity,
                source,
                latitude,
                longitude,
                upload_id
            FROM historical_readings
            ORDER BY timestamp DESC
            """,
            connection,
        )


def save_uploaded_historical(frame, filename):
    """Save an uploaded CSV and register its batch for safe removal."""
    init_db()

    if frame is None or frame.empty:
        return {"upload_id": None, "records": 0}

    upload_id = str(uuid.uuid4())

    with connect() as connection:
        connection.execute(
            """
            INSERT INTO upload_batches (
                upload_id,
                filename,
                imported_at,
                record_count
            )
            VALUES (?, ?, ?, 0)
            """,
            (upload_id, str(filename), _utc_now()),
        )

    inserted = _save_historical_rows(frame, upload_id=upload_id)

    with connect() as connection:
        connection.execute(
            """
            UPDATE upload_batches
            SET record_count = ?
            WHERE upload_id = ?
            """,
            (inserted, upload_id),
        )

    return {
        "upload_id": upload_id,
        "records": inserted,
    }


def list_upload_batches():
    """Return uploaded-file records for the dashboard."""
    init_db()

    with connect() as connection:
        return pd.read_sql_query(
            """
            SELECT
                upload_id,
                filename,
                imported_at,
                record_count
            FROM upload_batches
            ORDER BY imported_at DESC
            """,
            connection,
        )


def remove_upload_batch(upload_id):
    """Delete only historical records belonging to one uploaded file."""
    init_db()

    with connect() as connection:
        batch = connection.execute(
            """
            SELECT upload_id
            FROM upload_batches
            WHERE upload_id = ?
            """,
            (str(upload_id),),
        ).fetchone()

        if batch is None:
            return {"files": 0, "records": 0}

        cursor = connection.execute(
            """
            DELETE FROM historical_readings
            WHERE upload_id = ?
            """,
            (str(upload_id),),
        )
        removed_records = cursor.rowcount

        cursor = connection.execute(
            """
            DELETE FROM upload_batches
            WHERE upload_id = ?
            """,
            (str(upload_id),),
        )
        removed_files = cursor.rowcount

    return {
        "files": removed_files,
        "records": removed_records,
    }


def remove_all_upload_batches():
    """Remove tracked uploads without touching other historical sources."""
    init_db()

    with connect() as connection:
        removed_records = connection.execute(
            """
            SELECT COUNT(*)
            FROM historical_readings
            WHERE upload_id IN (
                SELECT upload_id FROM upload_batches
            )
            """
        ).fetchone()[0]

        removed_files = connection.execute(
            "SELECT COUNT(*) FROM upload_batches"
        ).fetchone()[0]

        connection.execute(
            """
            DELETE FROM historical_readings
            WHERE upload_id IN (
                SELECT upload_id FROM upload_batches
            )
            """
        )

        connection.execute("DELETE FROM upload_batches")

    return {
        "files": int(removed_files),
        "records": int(removed_records),
    }


def save_simulated(frame):
    """Save virtual IoT readings separately from real observations."""
    init_db()

    if frame is None or frame.empty:
        return 0

    required = {
        "station",
        "timestamp",
        "pm25",
        "pm10",
        "temperature",
        "humidity",
    }
    missing = required - set(frame.columns)

    if missing:
        raise ValueError(
            f"Simulated data is missing columns: {sorted(missing)}"
        )

    inserted = 0

    with connect() as connection:
        for _, row in frame.iterrows():
            station = _value(row.get("station"))
            timestamp = _timestamp(row.get("timestamp"))

            if station is None or timestamp is None:
                continue

            cursor = connection.execute(
                """
                INSERT INTO simulated_readings (
                    station_id,
                    timestamp,
                    pm25,
                    pm10,
                    temperature,
                    humidity,
                    device_status,
                    latitude,
                    longitude
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(station),
                    timestamp,
                    float(row["pm25"]),
                    float(row["pm10"]),
                    float(row["temperature"]),
                    float(row["humidity"]),
                    str(_value(row.get("device_status")) or "online"),
                    _value(row.get("latitude")),
                    _value(row.get("longitude")),
                ),
            )
            inserted += cursor.rowcount

    return inserted


def load_simulated():
    """Load virtual IoT readings."""
    init_db()

    with connect() as connection:
        return pd.read_sql_query(
            """
            SELECT
                reading_id,
                station_id AS station,
                timestamp,
                pm25,
                pm10,
                temperature,
                humidity,
                device_status,
                latitude,
                longitude
            FROM simulated_readings
            ORDER BY timestamp DESC
            """,
            connection,
        )


def save_openaq_observations(frame):
    """Store real OpenAQ observations, ignoring duplicate sensor readings."""
    init_db()

    if frame is None or frame.empty:
        return 0

    required = {
        "location_id",
        "sensor_id",
        "station",
        "pollutant",
        "timestamp",
        "value",
    }
    missing = required - set(frame.columns)

    if missing:
        raise ValueError(
            f"OpenAQ data is missing columns: {sorted(missing)}"
        )

    fetched_at = _utc_now()
    inserted = 0

    with connect() as connection:
        for _, row in frame.iterrows():
            timestamp = _timestamp(row.get("timestamp"))
            if timestamp is None:
                continue

            station = _value(row.get("station"))
            pollutant = _value(row.get("pollutant"))
            value = _value(row.get("value"))

            if station is None or pollutant is None or value is None:
                continue

            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO openaq_readings (
                    location_id,
                    sensor_id,
                    station,
                    city,
                    pollutant,
                    timestamp,
                    value,
                    unit,
                    latitude,
                    longitude,
                    source,
                    fetched_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(row["location_id"]),
                    int(row["sensor_id"]),
                    str(station),
                    _value(row.get("city")),
                    str(pollutant),
                    timestamp,
                    float(value),
                    _value(row.get("unit")),
                    _value(row.get("latitude")),
                    _value(row.get("longitude")),
                    str(_value(row.get("source")) or "OpenAQ API v3"),
                    str(_value(row.get("fetched_at")) or fetched_at),
                ),
            )

            inserted += cursor.rowcount

    return inserted


def load_openaq_observations():
    """Load real OpenAQ observations without mixing other data sources."""
    init_db()

    with connect() as connection:
        return pd.read_sql_query(
            """
            SELECT
                reading_id,
                location_id,
                sensor_id,
                station,
                city,
                pollutant,
                timestamp,
                value,
                unit,
                latitude,
                longitude,
                source,
                fetched_at
            FROM openaq_readings
            ORDER BY timestamp DESC
            """,
            connection,
        )
