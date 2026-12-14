
"""AEROPULSE AI - Read-only database diagnostics."""

import os
import hmac
import sqlite3
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import streamlit as st

from modules.table_style import display_dataframe
from config import DB_PATH

st.set_page_config(
    page_title="Database Diagnostics | AEROPULSE AI",
    page_icon="🗄️",
    layout="wide"
)

st.title("🗄️ Database Diagnostics")
st.caption("Administrator-only, read-only SQLite database inspection.")

# --------------------------------------------------
# ADMIN AUTHENTICATION
# --------------------------------------------------

admin_token = os.getenv("AEROPULSE_DIAGNOSTICS_TOKEN", "")

if not admin_token:
    st.error(
        "Diagnostics are disabled. Configure "
        "AEROPULSE_DIAGNOSTICS_TOKEN in Render environment variables."
    )
    st.stop()

entered_token = st.text_input(
    "Administrator access token",
    type="password"
)

if not entered_token:
    st.info("Enter your administrator token to continue.")
    st.stop()

if not hmac.compare_digest(entered_token, admin_token):
    st.error("Incorrect administrator token.")
    st.stop()

st.success("Administrator authentication successful.")

# --------------------------------------------------
# DATABASE FILE CHECK
# --------------------------------------------------

db_path = Path(DB_PATH).expanduser().resolve()

st.subheader("1. Database File Information")

col1, col2 = st.columns(2)

with col1:
    st.metric(
        "Database file exists",
        "Yes" if db_path.is_file() else "No"
    )

with col2:
    size_mb = (
        db_path.stat().st_size / (1024 * 1024)
        if db_path.is_file()
        else 0
    )
    st.metric("Database size", f"{size_mb:.2f} MB")

st.code(str(db_path), language="text")

if not db_path.is_file():
    st.warning(
        "The configured SQLite database file does not exist. "
        "No database was created by this diagnostics page."
    )
    st.stop()

# --------------------------------------------------
# PHASE 9E OPERATIONAL HEALTH (READ ONLY)
# --------------------------------------------------

from modules.health_monitor import get_system_health

st.subheader("2. Operational Health")
health = get_system_health(db_path=db_path)
db_health = health["database"]
config_health = health["configuration"]

health_col1, health_col2, health_col3 = st.columns(3)
with health_col1:
    st.metric("SQLite integrity", db_health["integrity"].upper())
with health_col2:
    st.metric("Database status", db_health["status"].upper())
with health_col3:
    st.metric("OpenAQ API key", config_health["openaq_api_key"].upper())

if db_health["status"] == "healthy":
    st.success("Database integrity and required application tables are healthy.")
elif db_health["status"] == "warning":
    st.warning(db_health["error"])
else:
    st.error(db_health["error"] or "Database health check failed.")

if db_health["missing_tables"]:
    st.caption("Missing tables: " + ", ".join(db_health["missing_tables"]))

st.caption(
    "Health checks use read-only SQLite access. Secret values are never displayed."
)

# --------------------------------------------------
# OPEN DATABASE IN READ-ONLY MODE
# --------------------------------------------------

try:
    encoded_path = quote(
        db_path.as_posix(),
        safe="/:"
    )

    connection = sqlite3.connect(
        f"file:{encoded_path}?mode=ro",
        uri=True,
        timeout=5
    )

    cursor = connection.cursor()

    # --------------------------------------------------
    # TABLE INFORMATION
    # --------------------------------------------------

    st.subheader("2. Database Tables")

    cursor.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """)

    tables = [row[0] for row in cursor.fetchall()]

    if tables:
        st.write("Tables found:", len(tables))
        display_dataframe(
            pd.DataFrame({"Table name": tables}),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.warning("No application tables found.")

    # --------------------------------------------------
    # RECORD COUNTS
    # --------------------------------------------------

    st.subheader("3. Stored Records")

    expected_tables = [
        "openaq_readings",
        "historical_readings",
        "simulated_readings",
        "predictions",
        "alerts",
        "openaq_collection_logs"
    ]

    counts = {}

    for table in expected_tables:
        if table in tables:
            cursor.execute(f'SELECT COUNT(*) FROM "{table}"')
            counts[table] = cursor.fetchone()[0]
        else:
            counts[table] = "Table not found"

    metrics = st.columns(3)

    display_tables = [
        ("openaq_readings", "OpenAQ observations"),
        ("historical_readings", "Historical records"),
        ("simulated_readings", "Simulated readings"),
    ]

    for index, (table, label) in enumerate(display_tables):
        with metrics[index]:
            value = counts[table]
            st.metric(label, f"{value:,}" if isinstance(value, int) else value)

    display_dataframe(
        pd.DataFrame(
            [
                {"Table": table, "Records": count}
                for table, count in counts.items()
            ]
        ),
        use_container_width=True,
        hide_index=True
    )

    # --------------------------------------------------
    # OPENAQ DETAILS
    # --------------------------------------------------

    st.subheader("4. OpenAQ Database Verification")

    if "openaq_readings" in tables:

        cursor.execute("""
            SELECT
                COUNT(*) AS total_records,
                COUNT(DISTINCT location_id) AS locations,
                COUNT(DISTINCT sensor_id) AS sensors,
                COUNT(DISTINCT pollutant) AS pollutants,
                MAX(timestamp) AS latest_observation,
                MAX(fetched_at) AS latest_collection
            FROM openaq_readings
        """)

        result = cursor.fetchone()

        c1, c2, c3, c4 = st.columns(4)

        c1.metric("Total observations", f"{result[0]:,}")
        c2.metric("Locations", f"{result[1]:,}")
        c3.metric("Sensors", f"{result[2]:,}")
        c4.metric("Pollutants", f"{result[3]:,}")

        st.write("Latest observation:", result[4] or "Unavailable")
        st.write("Latest collection:", result[5] or "Unavailable")

        cursor.execute("""
            SELECT
                station,
                pollutant,
                value,
                unit,
                timestamp,
                fetched_at
            FROM openaq_readings
            ORDER BY timestamp DESC
            LIMIT 10
        """)

        sample = cursor.fetchall()

        st.markdown("**Latest 10 stored observations**")

        display_dataframe(
            pd.DataFrame(
                sample,
                columns=[
                    "Station",
                    "Pollutant",
                    "Value",
                    "Unit",
                    "Observation timestamp",
                    "Fetched timestamp"
                ]
            ),
            use_container_width=True,
            hide_index=True
        )

    else:
        st.warning("The openaq_readings table does not exist.")

    # --------------------------------------------------
    # COLLECTION HISTORY
    # --------------------------------------------------

    st.subheader("5. API Collection History")

    if "openaq_collection_logs" in tables:

        cursor.execute("""
            SELECT
                started_at,
                completed_at,
                status,
                locations_found,
                sensors_processed,
                measurements_received,
                records_inserted,
                error_message
            FROM openaq_collection_logs
            ORDER BY id DESC
            LIMIT 20
        """)

        logs = cursor.fetchall()

        display_dataframe(
            pd.DataFrame(
                logs,
                columns=[
                    "Started",
                    "Completed",
                    "Status",
                    "Locations",
                    "Sensors",
                    "Received",
                    "Inserted",
                    "Error"
                ]
            ),
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No OpenAQ collection log table found.")

    connection.close()

    st.success("Database inspection completed successfully.")

except sqlite3.Error as error:
    st.error(f"Database inspection failed: {error}")

except Exception as error:
    st.error(f"Unexpected diagnostics error: {error}")
