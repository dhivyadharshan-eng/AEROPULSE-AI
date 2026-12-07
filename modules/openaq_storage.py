
import sqlite3
import pandas as pd

DB_PATH = "aeropulse.db"


def initialize_openaq_database():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS openaq_api_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location_id INTEGER NOT NULL,
                location_name TEXT,
                locality TEXT,
                latitude REAL,
                longitude REAL,
                sensor_id INTEGER NOT NULL,
                parameter TEXT NOT NULL,
                unit TEXT,
                value REAL NOT NULL,
                datetime_utc TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'OpenAQ API v3',

                UNIQUE(sensor_id, datetime_utc, value)
            )
        """)
        conn.commit()


def save_observations(records):
    if not records:
        return 0

    initialize_openaq_database()

    with sqlite3.connect(DB_PATH) as conn:
        before = conn.total_changes

        conn.executemany("""
            INSERT OR IGNORE INTO openaq_api_observations (
                location_id, location_name, locality,
                latitude, longitude, sensor_id,
                parameter, unit, value, datetime_utc, source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            (
                r["location_id"],
                r["location_name"],
                r["locality"],
                r["latitude"],
                r["longitude"],
                r["sensor_id"],
                r["parameter"],
                r["unit"],
                r["value"],
                r["datetime_utc"],
                r["source"]
            )
            for r in records
            if r.get("value") is not None
        ])

        inserted = conn.total_changes - before
        conn.commit()

    return inserted


def load_observations():
    initialize_openaq_database()

    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query("""
            SELECT *
            FROM openaq_api_observations
            ORDER BY datetime_utc DESC
        """, conn)


def get_observation_count():
    initialize_openaq_database()

    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute("""
            SELECT COUNT(*) FROM openaq_api_observations
        """).fetchone()[0]
