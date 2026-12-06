
"""OpenAQ API v3 connector for AEROPULSE AI.

Returns actual observations from OpenAQ stations.
Never generates or substitutes simulated measurements.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone

import pandas as pd
import requests

BASE_URL = "https://api.openaq.org/v3"
SOURCE_NAME = "OpenAQ API v3"
REQUEST_TIMEOUT = 25

POLLUTANT_MAP = {
    "pm25": "pm25",
    "pm2.5": "pm25",
    "pm₂.₅": "pm25",
    "pm10": "pm10",
}


class OpenAQError(RuntimeError):
    """Raised when OpenAQ cannot provide usable data."""


def get_api_key() -> str:
    """Read the key from Streamlit Secrets or an environment variable."""
    try:
        import streamlit as st
        key = st.secrets.get("OPENAQ_API_KEY", "")
        if key:
            return str(key).strip()
    except Exception:
        pass

    return os.getenv("OPENAQ_API_KEY", "").strip()


def _request(endpoint: str, api_key: str, params: dict | None = None) -> dict:
    if not api_key:
        raise OpenAQError(
            "OpenAQ API key is missing. Configure OPENAQ_API_KEY in "
            "Streamlit Secrets or your environment variables."
        )

    url = f"{BASE_URL}{endpoint}"
    headers = {
        "X-API-Key": api_key,
        "Accept": "application/json",
        "User-Agent": "AEROPULSE-AI/1.0",
    }

    last_error = None

    for attempt in range(3):
        try:
            response = requests.get(
                url,
                headers=headers,
                params=params or {},
                timeout=REQUEST_TIMEOUT,
            )

            if response.status_code == 401:
                raise OpenAQError(
                    "OpenAQ rejected the API key. Check that the key is valid."
                )

            if response.status_code == 429:
                time.sleep(2 ** attempt)
                continue

            response.raise_for_status()
            payload = response.json()

            if not isinstance(payload, dict):
                raise OpenAQError("OpenAQ returned an unexpected response.")

            return payload

        except OpenAQError:
            raise
        except requests.RequestException as exc:
            last_error = exc
            time.sleep(1 + attempt)

    raise OpenAQError(f"OpenAQ request failed: {last_error}")


def fetch_locations(
    latitude: float,
    longitude: float,
    radius_m: int = 30000,
    limit: int = 100,
) -> list[dict]:
    """Find monitoring locations around a coordinate."""
    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")
    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")
    if radius_m <= 0:
        raise ValueError("Search radius must be positive.")

    payload = _request(
        "/locations",
        get_api_key(),
        params={
            "coordinates": f"{latitude},{longitude}",
            "radius": radius_m,
            "limit": min(limit, 1000),
            "page": 1,
        },
    )

    return payload.get("results", [])


def fetch_latest_for_location(location: dict) -> list[dict]:
    """Fetch latest sensor values for one OpenAQ location."""
    location_id = location.get("id")
    if location_id is None:
        return []

    payload = _request(
        f"/locations/{int(location_id)}/latest",
        get_api_key(),
        params={"limit": 100, "page": 1},
    )

    sensors = {
        sensor.get("id"): sensor
        for sensor in location.get("sensors", [])
        if sensor.get("id") is not None
    }

    rows = []
    fetched_at = datetime.now(timezone.utc).isoformat()

    for item in payload.get("results", []):
        sensor_id = item.get("sensorsId")
        sensor = sensors.get(sensor_id, {})
        parameter = sensor.get("parameter") or {}

        raw_name = str(
            parameter.get("name")
            or parameter.get("displayName")
            or ""
        ).lower().strip()

        pollutant = POLLUTANT_MAP.get(raw_name)
        if pollutant is None:
            continue

        try:
            value = float(item["value"])
        except (KeyError, TypeError, ValueError):
            continue

        if value < 0:
            continue

        date_value = (item.get("datetime") or {}).get("utc")
        timestamp = pd.to_datetime(date_value, utc=True, errors="coerce")

        if pd.isna(timestamp):
            continue

        coordinates = item.get("coordinates") or {}
        location_coordinates = location.get("coordinates") or {}

        latitude = coordinates.get("latitude")
        longitude = coordinates.get("longitude")

        if latitude is None:
            latitude = location_coordinates.get("latitude")
        if longitude is None:
            longitude = location_coordinates.get("longitude")

        rows.append({
            "location_id": int(location_id),
            "sensor_id": int(sensor_id) if sensor_id is not None else None,
            "station": location.get("name") or f"OpenAQ location {location_id}",
            "city": location.get("locality"),
            "pollutant": pollutant,
            "timestamp": timestamp.isoformat(),
            "value": value,
            "unit": parameter.get("units"),
            "latitude": latitude,
            "longitude": longitude,
            "source": SOURCE_NAME,
            "fetched_at": fetched_at,
        })

    return rows


def fetch_nearby_observations(
    latitude: float,
    longitude: float,
    radius_m: int = 30000,
    max_locations: int = 30,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fetch latest PM2.5 and PM10 observations from nearby stations.

    Returns:
        observations: one row per sensor observation
        stations: station metadata for the locations returned
    """
    locations = fetch_locations(
        latitude=latitude,
        longitude=longitude,
        radius_m=radius_m,
        limit=min(max_locations, 100),
    )

    station_rows = []
    observation_rows = []

    for location in locations[:max_locations]:
        coords = location.get("coordinates") or {}

        station_rows.append({
            "location_id": location.get("id"),
            "station": location.get("name"),
            "city": location.get("locality"),
            "latitude": coords.get("latitude"),
            "longitude": coords.get("longitude"),
            "source": SOURCE_NAME,
        })

        try:
            observation_rows.extend(fetch_latest_for_location(location))
        except OpenAQError:
            # A single unavailable station should not stop the whole search.
            continue

    observations = pd.DataFrame(observation_rows)
    stations = pd.DataFrame(station_rows)

    if not observations.empty:
        observations = observations.drop_duplicates(
            subset=["sensor_id", "timestamp", "pollutant"]
        ).reset_index(drop=True)

    return observations, stations
