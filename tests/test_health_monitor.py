import sqlite3

from modules.health_monitor import (
    REQUIRED_TABLES,
    check_database_health,
    check_runtime_configuration,
    redact_sensitive_text,
)


def _make_database(path, include_all=True):
    with sqlite3.connect(path) as connection:
        names = REQUIRED_TABLES if include_all else {"openaq_readings"}
        for name in names:
            connection.execute(f'CREATE TABLE "{name}" (id INTEGER PRIMARY KEY)')


def test_database_health_is_read_only_and_healthy(tmp_path):
    path = tmp_path / "health.sqlite3"
    _make_database(path)
    before = path.stat().st_size

    result = check_database_health(path)

    assert result["status"] == "healthy"
    assert result["integrity"] == "ok"
    assert result["missing_tables"] == []
    assert path.stat().st_size == before


def test_database_health_reports_missing_file(tmp_path):
    result = check_database_health(tmp_path / "missing.sqlite3")
    assert result["status"] == "unavailable"
    assert result["exists"] is False


def test_database_health_reports_missing_tables(tmp_path):
    path = tmp_path / "partial.sqlite3"
    _make_database(path, include_all=False)
    result = check_database_health(path)
    assert result["status"] == "warning"
    assert "historical_readings" in result["missing_tables"]


def test_configuration_reports_presence_without_secret_values():
    result = check_runtime_configuration(api_key="secret-openaq-value")
    assert result["openaq_api_key"] == "configured"
    assert "secret-openaq-value" not in repr(result)


def test_sensitive_values_are_redacted():
    text = redact_sensitive_text(
        "request failed with secret-openaq-value and api_key=another-secret",
        secrets=("secret-openaq-value",),
    )
    assert "secret-openaq-value" not in text
    assert "another-secret" not in text
    assert "[REDACTED]" in text
