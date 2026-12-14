"""Read-only operational health checks for AEROPULSE AI.

Health checks never create, migrate, or modify the application's database and
never return secret values. They are intentionally lightweight and suitable
for the administrator diagnostics page.
"""

from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path
from urllib.parse import quote

from config import DB_PATH

REQUIRED_TABLES = {
    "monitoring_stations",
    "historical_readings",
    "simulated_readings",
    "predictions",
    "alerts",
    "openaq_readings",
    "openaq_collection_logs",
}


def redact_sensitive_text(value: object, secrets: tuple[str, ...] = ()) -> str:
    """Remove known credentials and common token-shaped values from log text."""
    message = str(value or "")
    for secret in secrets:
        if secret:
            message = message.replace(secret, "[REDACTED]")
    message = re.sub(
        r"(?i)(api[_-]?key|token|password|authorization)(\s*[:=]\s*)[^\s,;]+",
        r"\1\2[REDACTED]",
        message,
    )
    return message[:500]


def check_database_health(db_path: str | Path | None = None, timeout: float = 3.0) -> dict:
    """Inspect SQLite integrity and required tables using a read-only connection."""
    path = Path(db_path or DB_PATH).expanduser().resolve()
    result = {
        "status": "unavailable",
        "exists": path.is_file(),
        "size_bytes": path.stat().st_size if path.is_file() else 0,
        "integrity": "not_checked",
        "missing_tables": sorted(REQUIRED_TABLES),
        "error": None,
    }
    if not path.is_file():
        result["error"] = "Configured database file does not exist."
        return result

    connection = None
    try:
        encoded = quote(path.as_posix(), safe="/:")
        connection = sqlite3.connect(
            f"file:{encoded}?mode=ro", uri=True, timeout=timeout
        )
        connection.execute(f"PRAGMA busy_timeout = {int(timeout * 1000)}")
        integrity = connection.execute("PRAGMA quick_check").fetchone()
        result["integrity"] = str(integrity[0]) if integrity else "unknown"
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        result["missing_tables"] = sorted(REQUIRED_TABLES - tables)
        if result["integrity"].lower() != "ok":
            result["status"] = "error"
            result["error"] = "SQLite integrity check did not return ok."
        elif result["missing_tables"]:
            result["status"] = "warning"
            result["error"] = "One or more expected application tables are missing."
        else:
            result["status"] = "healthy"
    except (sqlite3.Error, OSError, ValueError) as exc:
        result["status"] = "error"
        result["error"] = redact_sensitive_text(exc)
    finally:
        if connection is not None:
            connection.close()
    return result


def check_runtime_configuration(api_key: str | None = None) -> dict:
    """Report whether required configuration exists without exposing values."""
    configured_key = api_key if api_key is not None else os.getenv("OPENAQ_API_KEY", "")
    return {
        "openaq_api_key": "configured" if str(configured_key).strip() else "missing",
        "database_path": "configured" if str(DB_PATH) else "missing",
        "diagnostics_token": (
            "configured" if os.getenv("AEROPULSE_DIAGNOSTICS_TOKEN") else "missing"
        ),
    }


def get_system_health(db_path: str | Path | None = None, api_key: str | None = None) -> dict:
    """Return a compact operational health report with no secret material."""
    return {
        "database": check_database_health(db_path=db_path),
        "configuration": check_runtime_configuration(api_key=api_key),
    }
