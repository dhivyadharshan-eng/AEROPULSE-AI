
import logging

from datetime import datetime, timezone

from modules.openaq_client import (
    OpenAQClient,
    OpenAQError
)

from modules.openaq_storage import (
    initialize_openaq_database,
    save_observations,
    log_collection
)
from modules.health_monitor import redact_sensitive_text


logger = logging.getLogger(__name__)


def run_collection(
    api_key,
    latitude,
    longitude,
    radius_km=10,
    days=7
):

    initialize_openaq_database()

    started = datetime.now(
        timezone.utc
    ).isoformat()

    client = None

    locations = 0
    sensors = 0
    received = 0
    inserted = 0

    try:

        client = OpenAQClient(api_key)

        data = client.collect_area(
            latitude=latitude,
            longitude=longitude,
            radius=radius_km * 1000,
            days=days
        )

        received = len(data)

        locations = len({
            x["location_id"] for x in data
        })

        sensors = len({
            x["sensor_id"] for x in data
        })

        inserted = save_observations(data)
        collection_stats = client.last_collection_stats
        failed_locations = collection_stats.get("failed_locations", 0)
        failed_sensors = collection_stats.get("failed_sensors", 0)
        status = "PARTIAL" if failed_locations or failed_sensors else "SUCCESS"

        log_collection(
            started,
            status,
            collection_stats.get("locations_selected", locations),
            collection_stats.get("sensors_selected", sensors),
            received,
            inserted,
            (
                f"Partial collection: {failed_locations} location request(s), "
                f"{failed_sensors} sensor request(s) failed."
                if status == "PARTIAL" else None
            ),
        )

        return {
            "status": status,
            "locations": locations,
            "sensors": sensors,
            "received": received,
            "inserted": inserted,
            "duplicates": received - inserted,
            "failed_locations": failed_locations,
            "failed_sensors": failed_sensors,
        }

    except Exception as exc:

        logger.exception("OpenAQ collection failed")

        log_collection(
            started,
            "FAILED",
            locations,
            sensors,
            received,
            inserted,
            redact_sensitive_text(exc, secrets=(api_key or "",))
        )

        raise

    finally:

        if client:
            client.close()
