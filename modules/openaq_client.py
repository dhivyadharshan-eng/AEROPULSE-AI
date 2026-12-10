"""Small, defensive client for OpenAQ API v3."""

import math
import os
import time
import logging

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests


BASE_URL = "https://api.openaq.org/v3"
DEFAULT_PAGE_LIMIT = 100
MAX_PAGE_LIMIT = 1000
DEFAULT_MAX_PAGES = 100
MAX_RETRIES = 4
REQUEST_TIMEOUT_SECONDS = 30

logger = logging.getLogger(__name__)


class OpenAQError(Exception):
    """Base exception for OpenAQ collection errors."""


class OpenAQAuthenticationError(OpenAQError):
    """The API key is missing, invalid, or lacks access."""


class OpenAQClientError(OpenAQError):
    """OpenAQ rejected a request because of its parameters or permissions."""


class OpenAQServerError(OpenAQError):
    """OpenAQ returned a server-side 5xx response after retries."""


class OpenAQNetworkError(OpenAQError):
    """The request could not complete because of a network/timeout error."""


def _positive_int(value, name, maximum=None):
    """Parse and validate a positive integer setting."""
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a positive integer.") from exc

    if parsed < 1:
        raise ValueError(f"{name} must be a positive integer.")

    if maximum is not None and parsed > maximum:
        raise ValueError(f"{name} must be no greater than {maximum}.")

    return parsed


def _retry_after_seconds(value):
    """Parse Retry-After as seconds or an HTTP date; return None if invalid."""
    if not value:
        return None

    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        pass

    try:
        retry_at = parsedate_to_datetime(value)
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        return max(
            0.0,
            (retry_at - datetime.now(timezone.utc)).total_seconds(),
        )
    except (TypeError, ValueError, OverflowError):
        return None


class OpenAQClient:
    def __init__(self, api_key=None):
        self.api_key = api_key or os.getenv("OPENAQ_API_KEY")
        if not self.api_key:
            raise OpenAQAuthenticationError(
                "OPENAQ_API_KEY is missing. Set it in the environment."
            )

        raw_limit = os.getenv("OPENAQ_PAGE_LIMIT", str(DEFAULT_PAGE_LIMIT))
        self.limit = _positive_int(
            raw_limit, "OPENAQ_PAGE_LIMIT", maximum=MAX_PAGE_LIMIT
        )

        raw_pages = os.getenv("OPENAQ_MAX_PAGES", str(DEFAULT_MAX_PAGES))
        self.max_pages = _positive_int(raw_pages, "OPENAQ_MAX_PAGES")

        self.session = requests.Session()
        self.session.headers.update({
            "X-API-Key": self.api_key,
            "Accept": "application/json",
        })

    def get(self, endpoint, params=None):
        """GET one API page, retrying transient 429/5xx/network failures."""
        url = f"{BASE_URL}{endpoint}"
        last_server_status = None
        last_network_error = None

        for attempt in range(MAX_RETRIES):
            try:
                response = self.session.get(
                    url,
                    params=params,
                    timeout=REQUEST_TIMEOUT_SECONDS,
                )
            except requests.RequestException as exc:
                last_network_error = exc
                if attempt + 1 == MAX_RETRIES:
                    break
                time.sleep(min(2 ** attempt, 15))
                continue

            status = response.status_code

            if status in (401, 403):
                raise OpenAQAuthenticationError(
                    f"OpenAQ authentication failed (HTTP {status}). "
                    "Check that OPENAQ_API_KEY is valid and enabled."
                )

            if status == 429:
                if attempt + 1 == MAX_RETRIES:
                    raise OpenAQClientError(
                        "OpenAQ rate limit persisted after retries (HTTP 429). "
                        "Wait before trying again."
                    )

                delay = _retry_after_seconds(
                    response.headers.get("Retry-After")
                )
                if delay is None:
                    delay = min(2 ** attempt, 30)
                time.sleep(min(delay, 60))
                continue

            if 500 <= status <= 599:
                last_server_status = status
                if attempt + 1 == MAX_RETRIES:
                    break
                time.sleep(min(2 ** attempt, 15))
                continue

            if 400 <= status <= 499:
                # Do not include the full URL: it may contain sensitive query
                # values and can make error messages unnecessarily noisy.
                detail = response.text[:300].strip()
                suffix = f" Response: {detail}" if detail else ""
                raise OpenAQClientError(
                    f"OpenAQ rejected the request (HTTP {status}).{suffix}"
                )

            try:
                payload = response.json()
            except ValueError as exc:
                raise OpenAQError(
                    "OpenAQ returned a successful HTTP status but invalid JSON."
                ) from exc

            if not isinstance(payload, dict):
                raise OpenAQError(
                    "OpenAQ returned an unexpected response format."
                )

            return payload

        if last_server_status is not None:
            raise OpenAQServerError(
                "OpenAQ returned HTTP "
                f"{last_server_status} after {MAX_RETRIES} attempts. "
                "This is an upstream server response; retry the collection "
                "later and check the OpenAQ response/status if it persists."
            )

        raise OpenAQNetworkError(
            f"OpenAQ request failed after {MAX_RETRIES} attempts due to "
            f"a network or timeout error: {last_network_error}"
        ) from last_network_error

    def paginate(self, endpoint, params=None):
        """Collect pages with a conservative page size and bounded requests."""
        page_params = dict(params or {})
        page_params["limit"] = self.limit

        results = []

        for page in range(1, self.max_pages + 1):
            page_params["page"] = page
            response = self.get(endpoint, page_params)

            batch = response.get("results")
            if not isinstance(batch, list):
                raise OpenAQError(
                    "OpenAQ response is missing a valid 'results' list."
                )

            if not batch:
                break

            results.extend(batch)

            meta = response.get("meta") or {}
            found = meta.get("found")

            # OpenAQ may return found as an integer, null, or a string.
            if found is not None:
                try:
                    if len(results) >= int(found):
                        break
                except (TypeError, ValueError):
                    logger.debug("Ignoring unparseable OpenAQ meta.found value")

            if len(batch) < self.limit:
                break

        return results

    @staticmethod
    def _validate_area(latitude, longitude, radius):
        """Validate coordinates and radius before making an API request."""
        try:
            latitude = float(latitude)
            longitude = float(longitude)
            radius = float(radius)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "Latitude, longitude, and radius must be numeric."
            ) from exc

        if not math.isfinite(latitude) or not -90 <= latitude <= 90:
            raise ValueError("Latitude must be between -90 and 90.")

        if not math.isfinite(longitude) or not -180 <= longitude <= 180:
            raise ValueError("Longitude must be between -180 and 180.")

        # OpenAQ documents a maximum search radius of 25,000 metres.
        if (
            not math.isfinite(radius)
            or not radius.is_integer()
            or not 1 <= radius <= 25000
        ):
            raise ValueError(
                "Radius must be a whole number from 1 to 25,000 metres."
            )

        return latitude, longitude, int(radius)

    def find_locations(self, latitude, longitude, radius=10000):
        latitude, longitude, radius = self._validate_area(
            latitude, longitude, radius
        )

        return self.paginate(
            "/locations",
            {
                "coordinates": f"{latitude},{longitude}",
                "radius": radius,
                "iso": "IN",
            },
        )

    def get_location_sensors(self, location_id):
        location_id = _positive_int(location_id, "location_id")
        return self.paginate(f"/locations/{location_id}/sensors")

    def get_measurements(
        self,
        sensor_id,
        days=7,
        start_time=None,
        end_time=None,
    ):
        sensor_id = _positive_int(sensor_id, "sensor_id")
        days = _positive_int(days, "days")

        end = end_time or datetime.now(timezone.utc)
        start = start_time or (end - timedelta(days=days))

        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError("Use timezone-aware datetimes.")

        if start >= end:
            raise ValueError("Measurement start time must be before end time.")

        return self.paginate(
            f"/sensors/{sensor_id}/measurements",
            {
                "datetime_from": start.isoformat(),
                "datetime_to": end.isoformat(),
            },
        )

    def collect_area(
        self,
        latitude,
        longitude,
        radius=10000,
        days=7,
        max_locations=20,
        max_sensors=100,
    ):
        max_locations = _positive_int(max_locations, "max_locations")
        max_sensors = _positive_int(max_sensors, "max_sensors")

        locations = self.find_locations(latitude, longitude, radius)
        collected = []
        sensor_count = 0

        for location in locations[:max_locations]:
            location_id = location.get("id")
            if not location_id:
                continue

            sensors = self.get_location_sensors(location_id)

            for sensor in sensors:
                if sensor_count >= max_sensors:
                    return collected

                sensor_id = sensor.get("id")
                if not sensor_id:
                    continue

                sensor_count += 1
                parameter = sensor.get("parameter") or {}
                measurements = self.get_measurements(sensor_id, days=days)
                coordinates = location.get("coordinates") or {}

                for measurement in measurements:
                    period = measurement.get("period") or {}
                    date_info = period.get("datetimeFrom") or {}
                    timestamp = (
                        date_info.get("utc")
                        or (measurement.get("datetime") or {}).get("utc")
                    )
                    if not timestamp:
                        continue

                    try:
                        value = float(measurement.get("value"))
                    except (TypeError, ValueError):
                        continue

                    if not math.isfinite(value):
                        continue

                    point = measurement.get("coordinates") or coordinates

                    # Keep these field names aligned with
                    # database.db.save_openaq_observations().
                    collected.append({
                        "location_id": location_id,
                        "sensor_id": sensor_id,
                        "station": location.get("name")
                        or f"Station {location_id}",
                        "city": location.get("locality"),
                        "pollutant": parameter.get("name"),
                        "timestamp": timestamp,
                        "value": value,
                        "unit": parameter.get("units"),
                        "latitude": point.get("latitude"),
                        "longitude": point.get("longitude"),
                        "source": "OpenAQ API v3",
                    })

        return collected

    def close(self):
        self.session.close()
