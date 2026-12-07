
import pandas as pd

from datetime import datetime, timezone

from database.db import (
    init_db,
    connect,
    save_openaq_observations,
    load_openaq_observations
)


def initialize_openaq_database():

    init_db()

    with connect() as conn:

        conn.executescript("""

        CREATE TABLE IF NOT EXISTS openaq_collection_logs (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            started_at TEXT NOT NULL,

            completed_at TEXT,

            status TEXT NOT NULL,

            locations_found INTEGER DEFAULT 0,

            sensors_processed INTEGER DEFAULT 0,

            measurements_received INTEGER DEFAULT 0,

            records_inserted INTEGER DEFAULT 0,

            error_message TEXT

        );

        CREATE TABLE IF NOT EXISTS openaq_checkpoints (

            sensor_id INTEGER PRIMARY KEY,

            last_successful_timestamp TEXT,

            updated_at TEXT NOT NULL

        );

        """)

    return True


def save_observations(records):

    if not records:
        return 0

    initialize_openaq_database()

    fetched_at = datetime.now(
        timezone.utc
    ).isoformat()

    rows = []

    for record in records:

        timestamp = record.get("timestamp")
        pollutant = record.get("pollutant")

        if not timestamp or not pollutant:
            continue

        rows.append({

            "location_id": record["location_id"],

            "sensor_id": record["sensor_id"],

            "station": record["station"],

            "city": record.get("city"),

            "pollutant": pollutant,

            "timestamp": timestamp,

            "value": float(record["value"]),

            "unit": record.get("unit"),

            "latitude": record.get("latitude"),

            "longitude": record.get("longitude"),

            "source": "OpenAQ API v3",

            "fetched_at": fetched_at

        })

    if not rows:
        return 0

    return save_openaq_observations(
        pd.DataFrame(rows)
    )


def load_observations():

    initialize_openaq_database()

    return load_openaq_observations()


def get_observation_count():

    initialize_openaq_database()

    with connect() as conn:

        return conn.execute(
            "SELECT COUNT(*) FROM openaq_readings"
        ).fetchone()[0]


def log_collection(
    started_at,
    status,
    locations=0,
    sensors=0,
    received=0,
    inserted=0,
    error=None
):

    initialize_openaq_database()

    with connect() as conn:

        conn.execute("""

            INSERT INTO openaq_collection_logs (

                started_at,
                completed_at,
                status,
                locations_found,
                sensors_processed,
                measurements_received,
                records_inserted,
                error_message

            )

            VALUES (?, ?, ?, ?, ?, ?, ?, ?)

        """, (

            started_at,

            datetime.now(timezone.utc).isoformat(),

            status,

            locations,

            sensors,

            received,

            inserted,

            error

        ))


def get_collection_logs(limit=50):

    initialize_openaq_database()

    with connect() as conn:

        return pd.read_sql_query("""

            SELECT *

            FROM openaq_collection_logs

            ORDER BY id DESC

            LIMIT ?

        """, conn, params=(limit,))
