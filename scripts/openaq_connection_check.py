
import logging
from modules.openaq_client import OpenAQClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

client = None

try:
    client = OpenAQClient()

    print("\nAEROPULSE AI - OPENAQ CONNECTION TEST")
    print("=" * 45)

    # Chennai coordinates
    latitude = 13.0827
    longitude = 80.2707

    locations = client.find_locations(
        latitude,
        longitude,
        radius=10000
    )

    print(f"\nLocations found: {len(locations)}")

    for location in locations[:10]:
        print(
            location.get("id"),
            location.get("name"),
            location.get("locality")
        )

    print("\nStarting measurement collection...")

    observations = client.collect_area(
        latitude=latitude,
        longitude=longitude,
        radius=10000,
        days=7,
        max_locations=20,
        max_sensors=100
    )

    print("\nCOLLECTION RESULTS")
    print("=" * 45)
    print("Observations:", len(observations))

    if observations:
        print("\nSample observation:")
        print(observations[0])

    print("\nOpenAQ test completed.")

except Exception as error:
    print("\nOPENAQ TEST FAILED")
    print(type(error).__name__, error)

finally:
    if client:
        client.close()
