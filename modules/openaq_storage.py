"""AEROPULSE AI - OpenAQ database storage."""

import os

import pandas as pd

from datetime import datetime, timezone

from modules.cache_utils import cache_data, clear_data_cache
from modules.health_monitor import redact_sensitive_text

from database.db import (
    init_db,
    connect,
    save_openaq_observations,
    load_openaq_observations,
)


def initialize_openaq_database():
    """Initialize the central database schema."""
    return init_db()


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
            "fetched_at": fetched_at,
        })

    if not rows:
        return 0

    inserted = save_openaq_observations(pd.DataFrame(rows))
    if inserted:
        # Clear page-level and shared caches together so newly committed
        # observations appear immediately throughout the application.
        clear_data_cache()
    return inserted


@cache_data(ttl=60, show_spinner=False)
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
    error=None,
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
            redact_sensitive_text(
                error,
                secrets=(os.getenv("OPENAQ_API_KEY", ""),),
            ) if error else None,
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
