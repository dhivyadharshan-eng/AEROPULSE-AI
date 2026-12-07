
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

        log_collection(
            started,
            "SUCCESS",
            locations,
            sensors,
            received,
            inserted
        )

        return {

            "status": "SUCCESS",

            "locations": locations,

            "sensors": sensors,

            "received": received,

            "inserted": inserted,

            "duplicates": received - inserted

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
            str(exc)
        )

        raise

    finally:

        if client:
            client.close()
