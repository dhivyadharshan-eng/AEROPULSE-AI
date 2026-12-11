
"""Defensive OpenAQ API v3 client for AEROPULSE AI."""

import logging
import math
import os
import time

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


# ============================================================
# CUSTOM EXCEPTIONS
# ============================================================

class OpenAQError(Exception):
    """Base OpenAQ exception."""


class OpenAQAuthenticationError(OpenAQError):
    """Authentication failure."""


class OpenAQClientError(OpenAQError):
    """Invalid request or API rejection."""


class OpenAQServerError(OpenAQError):
    """OpenAQ server failure."""


class OpenAQNetworkError(OpenAQError):
    """Network or timeout failure."""


# ============================================================
# VALIDATION HELPERS
# ============================================================

def positive_int(value, name, maximum=None):
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"{name} must be a positive integer."
        ) from exc

    if parsed < 1:
        raise ValueError(f"{name} must be positive.")

    if maximum is not None and parsed > maximum:
        raise ValueError(
            f"{name} cannot exceed {maximum}."
        )

    return parsed


def retry_after_seconds(value):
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
            (retry_at - datetime.now(timezone.utc)).total_seconds()
        )

    except (TypeError, ValueError, OverflowError):
        return None


# ============================================================
# OPENAQ CLIENT
# ============================================================

class OpenAQClient:

    def __init__(self, api_key=None):

        self.api_key = api_key or os.getenv("OPENAQ_API_KEY")

        if not self.api_key:
            raise OpenAQAuthenticationError(
                "OPENAQ_API_KEY is missing."
            )

        self.limit = positive_int(
            os.getenv(
                "OPENAQ_PAGE_LIMIT",
                str(DEFAULT_PAGE_LIMIT)
            ),
            "OPENAQ_PAGE_LIMIT",
            MAX_PAGE_LIMIT
        )

        self.max_pages = positive_int(
            os.getenv(
                "OPENAQ_MAX_PAGES",
                str(DEFAULT_MAX_PAGES)
            ),
            "OPENAQ_MAX_PAGES"
        )

        self.session = requests.Session()

        self.session.headers.update({
            "X-API-Key": self.api_key,
            "Accept": "application/json",
            "User-Agent": "AEROPULSE-AI/1.0"
        })

    # --------------------------------------------------------
    # HTTP REQUEST WITH RETRIES
    # --------------------------------------------------------

    def get(self, endpoint, params=None):

        url = f"{BASE_URL}{endpoint}"

        last_server_status = None
        last_network_error = None

        for attempt in range(MAX_RETRIES):

            try:
                response = self.session.get(
                    url,
                    params=params,
                    timeout=REQUEST_TIMEOUT_SECONDS
                )

            except requests.RequestException as exc:

                last_network_error = exc

                logger.warning(
                    "OpenAQ network error on attempt %s/%s: %s",
                    attempt + 1,
                    MAX_RETRIES,
                    exc
                )

                if attempt + 1 == MAX_RETRIES:
                    break

                time.sleep(min(2 ** attempt, 15))
                continue

            status = response.status_code

            if status in (401, 403):
                raise OpenAQAuthenticationError(
                    f"OpenAQ authentication failed: HTTP {status}. "
                    "Check OPENAQ_API_KEY."
                )

            # RATE LIMIT
            if status == 429:

                if attempt + 1 == MAX_RETRIES:
                    raise OpenAQClientError(
                        "OpenAQ rate limit persisted after retries."
                    )

                delay = retry_after_seconds(
                    response.headers.get("Retry-After")
                )

                if delay is None:
                    delay = min(2 ** attempt, 30)

                logger.warning(
                    "OpenAQ rate limited. Retrying in %.1f seconds.",
                    delay
                )

                time.sleep(min(delay, 60))
                continue

            # SERVER ERROR
            if 500 <= status <= 599:

                last_server_status = status

                logger.warning(
                    "OpenAQ server error HTTP %s. Attempt %s/%s.",
                    status,
                    attempt + 1,
                    MAX_RETRIES
                )

                if attempt + 1 == MAX_RETRIES:
                    break

                time.sleep(min(2 ** attempt, 15))
                continue

            # OTHER CLIENT ERRORS
            if 400 <= status <= 499:

                detail = response.text[:300].strip()

                raise OpenAQClientError(
                    f"OpenAQ rejected request: HTTP {status}. "
                    f"{detail}"
                )

            # SUCCESS
            try:
                payload = response.json()

            except ValueError as exc:
                raise OpenAQError(
                    "OpenAQ returned invalid JSON."
                ) from exc

            if not isinstance(payload, dict):
                raise OpenAQError(
                    "Unexpected OpenAQ response format."
                )

            return payload

        if last_server_status is not None:
            raise OpenAQServerError(
                f"OpenAQ returned HTTP {last_server_status} "
                f"after {MAX_RETRIES} attempts."
            )

        raise OpenAQNetworkError(
            f"OpenAQ network failure after {MAX_RETRIES} attempts: "
            f"{last_network_error}"
        ) from last_network_error

    # --------------------------------------------------------
    # PAGINATION
    # --------------------------------------------------------

    def paginate(self, endpoint, params=None):

        page_params = dict(params or {})
        page_params["limit"] = self.limit

        results = []

        for page in range(1, self.max_pages + 1):

            page_params["page"] = page

            response = self.get(
                endpoint,
                page_params
            )

            batch = response.get("results")

            if not isinstance(batch, list):
                raise OpenAQError(
                    "OpenAQ response is missing results list."
                )

            if not batch:
                break

            results.extend(batch)

            meta = response.get("meta") or {}
            found = meta.get("found")

            if found is not None:
                try:
                    if len(results) >= int(found):
                        break
                except (TypeError, ValueError):
                    logger.debug(
                        "Ignoring invalid meta.found value."
                    )

            if len(batch) < self.limit:
                break

            if page == self.max_pages:
                logger.warning(
                    "Maximum page limit reached for %s. "
                    "Collection may be incomplete.",
                    endpoint
                )

        return results

    # --------------------------------------------------------
    # LOCATION VALIDATION
    # --------------------------------------------------------

    @staticmethod
    def validate_area(latitude, longitude, radius):

        try:
            latitude = float(latitude)
            longitude = float(longitude)
            radius = float(radius)

        except (TypeError, ValueError) as exc:
            raise ValueError(
                "Latitude, longitude and radius must be numeric."
            ) from exc

        if not math.isfinite(latitude) or not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude.")

        if not math.isfinite(longitude) or not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude.")

        if (
            not math.isfinite(radius)
            or not radius.is_integer()
            or not 1 <= radius <= 25000
        ):
            raise ValueError(
                "Radius must be a whole number between 1 and 25000."
            )

        return latitude, longitude, int(radius)

    # --------------------------------------------------------
    # FIND LOCATIONS
    # --------------------------------------------------------

    def find_locations(
        self,
        latitude,
        longitude,
        radius=10000
    ):

        latitude, longitude, radius = self.validate_area(
            latitude,
            longitude,
            radius
        )

        return self.paginate(
            "/locations",
            {
                "coordinates": f"{latitude},{longitude}",
                "radius": radius,
                "iso": "IN"
            }
        )

    # --------------------------------------------------------
    # GET LOCATION SENSORS
    # --------------------------------------------------------

    def get_location_sensors(self, location_id):

        location_id = positive_int(
            location_id,
            "location_id"
        )

        return self.paginate(
            f"/locations/{location_id}/sensors"
        )

    # --------------------------------------------------------
    # GET MEASUREMENTS
    # --------------------------------------------------------

    def get_measurements(
        self,
        sensor_id,
        days=7,
        start_time=None,
        end_time=None
    ):

        sensor_id = positive_int(sensor_id, "sensor_id")
        days = positive_int(days, "days")

        end = end_time or datetime.now(timezone.utc)
        start = start_time or (
            end - timedelta(days=days)
        )

        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError(
                "Use timezone-aware datetimes."
            )

        if start >= end:
            raise ValueError(
                "Start time must be before end time."
            )

        return self.paginate(
            f"/sensors/{sensor_id}/measurements",
            {
                "datetime_from": start.isoformat(),
                "datetime_to": end.isoformat()
            }
        )

    # --------------------------------------------------------
    # COLLECT MEASUREMENTS FOR AN AREA
    # --------------------------------------------------------

    def collect_area(
        self,
        latitude,
        longitude,
        radius=10000,
        days=7,
        max_locations=20,
        max_sensors=100
    ):

        max_locations = positive_int(
            max_locations,
            "max_locations"
        )

        max_sensors = positive_int(
            max_sensors,
            "max_sensors"
        )

        days = positive_int(days, "days")

        locations = self.find_locations(
            latitude,
            longitude,
            radius
        )

        collected = []

        sensor_count = 0
        failed_locations = 0
        failed_sensors = 0

        logger.info(
            "OpenAQ discovered %s locations.",
            len(locations)
        )

        selected_locations = locations[:max_locations]

        if len(locations) > max_locations:
            logger.warning(
                "Location limit reached. Using %s of %s locations.",
                max_locations,
                len(locations)
            )

        for location in selected_locations:

            location_id = location.get("id")

            if not location_id:
                continue

            # Get sensors without aborting the whole collection
            try:
                sensors = self.get_location_sensors(
                    location_id
                )

            except OpenAQError:
                failed_locations += 1

                logger.exception(
                    "Failed to collect sensors for location %s.",
                    location_id
                )

                continue

            for sensor in sensors:

                if sensor_count >= max_sensors:
                    logger.warning(
                        "Maximum sensor limit reached: %s",
                        max_sensors
                    )

                    break

                sensor_id = sensor.get("id")

                if not sensor_id:
                    continue

                sensor_count += 1

                parameter = sensor.get("parameter") or {}

                try:
                    measurements = self.get_measurements(
                        sensor_id,
                        days=days
                    )

                except OpenAQError:

                    failed_sensors += 1

                    logger.exception(
                        "Measurement collection failed for sensor %s.",
                        sensor_id
                    )

                    continue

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
                        value = float(
                            measurement.get("value")
                        )

                    except (TypeError, ValueError):
                        continue

                    if not math.isfinite(value):
                        continue

                    point = (
                        measurement.get("coordinates")
                        or coordinates
                    )

                    collected.append({
                        "location_id": location_id,
                        "sensor_id": sensor_id,
                        "station": (
                            location.get("name")
                            or f"Station {location_id}"
                        ),
                        "city": location.get("locality"),
                        "pollutant": parameter.get("name"),
                        "timestamp": timestamp,
                        "value": value,
                        "unit": parameter.get("units"),
                        "latitude": point.get("latitude"),
                        "longitude": point.get("longitude"),
                        "source": "OpenAQ API v3"
                    })

        logger.info(
            "OpenAQ collection finished. "
            "Measurements=%s, Sensors=%s, "
            "Failed locations=%s, Failed sensors=%s",
            len(collected),
            sensor_count,
            failed_locations,
            failed_sensors
        )

        return collected

    # --------------------------------------------------------
    # CLOSE SESSION
    # --------------------------------------------------------

    def close(self):

        if self.session:
            self.session.close()
