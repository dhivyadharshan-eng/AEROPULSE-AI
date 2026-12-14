
"""Defensive OpenAQ API v3 client for AEROPULSE AI."""

import logging
import math
import os
import time
import threading
import random
from concurrent.futures import ThreadPoolExecutor

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests


BASE_URL = "https://api.openaq.org/v3"

DEFAULT_PAGE_LIMIT = 100
MAX_PAGE_LIMIT = 1000
DEFAULT_MAX_PAGES = 100

MAX_RETRIES = 4
REQUEST_TIMEOUT_SECONDS = 30
MAX_ALLOWED_RETRIES = 6
MAX_ALLOWED_TIMEOUT_SECONDS = 120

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

        self.api_key = (api_key or os.getenv("OPENAQ_API_KEY") or "").strip()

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

        self.max_workers = positive_int(
            os.getenv("OPENAQ_MAX_WORKERS", "4"),
            "OPENAQ_MAX_WORKERS",
            maximum=8,
        )
        self.max_retries = positive_int(
            os.getenv("OPENAQ_MAX_RETRIES", str(MAX_RETRIES)),
            "OPENAQ_MAX_RETRIES",
            maximum=MAX_ALLOWED_RETRIES,
        )
        try:
            self.request_timeout = float(os.getenv(
                "OPENAQ_REQUEST_TIMEOUT_SECONDS", str(REQUEST_TIMEOUT_SECONDS)
            ))
        except (TypeError, ValueError) as exc:
            raise ValueError("OPENAQ_REQUEST_TIMEOUT_SECONDS must be numeric.") from exc
        if not math.isfinite(self.request_timeout) or not 1 <= self.request_timeout <= MAX_ALLOWED_TIMEOUT_SECONDS:
            raise ValueError(
                f"OPENAQ_REQUEST_TIMEOUT_SECONDS must be between 1 and {MAX_ALLOWED_TIMEOUT_SECONDS}."
            )

        self.last_collection_stats = {
            "failed_locations": 0, "failed_sensors": 0,
            "locations_selected": 0, "sensors_selected": 0,
        }

        # Each worker owns its requests.Session. This avoids sharing mutable
        # session state across threads while allowing bounded parallel I/O.
        self._thread_local = threading.local()
        self._sessions = []
        self._sessions_lock = threading.Lock()
        self.session = self._new_session()
        self._sessions.append(self.session)

    def _new_session(self):
        session = requests.Session()
        session.headers.update({
            "X-API-Key": self.api_key,
            "Accept": "application/json",
            "User-Agent": "AEROPULSE-AI/1.0",
        })
        return session

    def _get_session(self):
        session = getattr(self._thread_local, "session", None)
        if session is None:
            session = self._new_session()
            self._thread_local.session = session
            with self._sessions_lock:
                self._sessions.append(session)
        return session

    # --------------------------------------------------------
    # HTTP REQUEST WITH RETRIES
    # --------------------------------------------------------

    def get(self, endpoint, params=None):

        url = f"{BASE_URL}{endpoint}"

        last_server_status = None
        last_network_error = None

        for attempt in range(self.max_retries):

            try:
                response = self._get_session().get(
                    url,
                    params=params,
                    timeout=self.request_timeout
                )

            except requests.RequestException as exc:

                last_network_error = exc

                logger.warning(
                    "OpenAQ network error on attempt %s/%s: %s",
                    attempt + 1,
                    self.max_retries,
                    exc
                )

                if attempt + 1 == self.max_retries:
                    break

                time.sleep(min((2 ** attempt) * random.uniform(0.8, 1.2), 15))
                continue

            status = response.status_code

            if status in (401, 403):
                raise OpenAQAuthenticationError(
                    f"OpenAQ authentication failed: HTTP {status}. "
                    "Check OPENAQ_API_KEY."
                )

            # RATE LIMIT
            if status == 429:

                if attempt + 1 == self.max_retries:
                    raise OpenAQClientError(
                        "OpenAQ rate limit persisted after retries."
                    )

                delay = retry_after_seconds(
                    response.headers.get("Retry-After")
                )

                if delay is None:
                    delay = min((2 ** attempt) * random.uniform(0.8, 1.2), 30)

                logger.warning(
                    "OpenAQ rate limited. Retrying in %.1f seconds.",
                    delay
                )

                time.sleep(min(delay, 60))
                continue

            # SERVER ERROR
            if status in (408, 425) or 500 <= status <= 599:

                last_server_status = status

                logger.warning(
                    "OpenAQ server error HTTP %s. Attempt %s/%s.",
                    status,
                    attempt + 1,
                    self.max_retries
                )

                if attempt + 1 == self.max_retries:
                    break

                time.sleep(min((2 ** attempt) * random.uniform(0.8, 1.2), 15))
                continue

            # OTHER CLIENT ERRORS
            if 400 <= status <= 499:

                # Do not echo the remote response body: providers can include
                # request metadata that should not be copied into user-facing logs.
                raise OpenAQClientError(
                    f"OpenAQ rejected request: HTTP {status}. "
                    "Check the request parameters and API access."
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
                f"after {self.max_retries} attempts."
            )

        raise OpenAQNetworkError(
            f"OpenAQ network failure after {self.max_retries} attempts. "
            "Check network connectivity and retry."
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
        failed_locations = 0
        failed_sensors = 0

        logger.info(
            "OpenAQ discovered %s locations.",
            len(locations)
        )

        selected_locations = locations[:max_locations]
        self.last_collection_stats = {
            "failed_locations": 0,
            "failed_sensors": 0,
            "locations_selected": len(selected_locations),
            "sensors_selected": 0,
        }
        if len(locations) > max_locations:
            logger.warning(
                "Location limit reached. Using %s of %s locations.",
                max_locations,
                len(locations),
            )

        # Fetch sensor metadata concurrently, preserving location order.
        def fetch_location_sensors(location):
            location_id = location.get("id")
            if not location_id:
                return location, []
            try:
                return location, self.get_location_sensors(location_id)
            except OpenAQError:
                logger.exception(
                    "Failed to collect sensors for location %s.",
                    location_id,
                )
                return location, None

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            location_results = list(
                executor.map(fetch_location_sensors, selected_locations)
            )

        sensor_jobs = []
        for location, sensors in location_results:
            if sensors is None:
                failed_locations += 1
                continue
            for sensor in sensors:
                if len(sensor_jobs) >= max_sensors:
                    break
                if sensor.get("id"):
                    sensor_jobs.append((location, sensor))

        if len(sensor_jobs) >= max_sensors:
            logger.warning("Maximum sensor limit reached: %s", max_sensors)

        # Measurement requests are the dominant network cost. Fetch them with
        # a small configurable worker pool; each thread has its own HTTP session.
        def fetch_sensor_measurements(job):
            location, sensor = job
            sensor_id = sensor.get("id")
            try:
                measurements = self.get_measurements(sensor_id, days=days)
                return location, sensor, measurements
            except OpenAQError:
                logger.exception(
                    "Measurement collection failed for sensor %s.",
                    sensor_id,
                )
                return location, sensor, None

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            measurement_results = list(
                executor.map(fetch_sensor_measurements, sensor_jobs)
            )

        for location, sensor, measurements in measurement_results:
            if measurements is None:
                failed_sensors += 1
                continue

            location_id = location.get("id")
            sensor_id = sensor.get("id")
            parameter = sensor.get("parameter") or {}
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
                collected.append({
                    "location_id": location_id,
                    "sensor_id": sensor_id,
                    "station": location.get("name") or f"Station {location_id}",
                    "city": location.get("locality"),
                    "pollutant": parameter.get("name"),
                    "timestamp": timestamp,
                    "value": value,
                    "unit": parameter.get("units"),
                    "latitude": point.get("latitude"),
                    "longitude": point.get("longitude"),
                    "source": "OpenAQ API v3",
                })

        sensor_count = len(sensor_jobs)
        self.last_collection_stats = {
            "failed_locations": failed_locations,
            "failed_sensors": failed_sensors,
            "locations_selected": len(selected_locations),
            "sensors_selected": sensor_count,
        }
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
        with self._sessions_lock:
            sessions = list(self._sessions)
            self._sessions.clear()
        for session in sessions:
            try:
                session.close()
            except Exception:
                logger.debug("Unable to close an OpenAQ HTTP session.", exc_info=True)
