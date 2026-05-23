import time
import json
import random
from datetime import datetime, timezone
from google.cloud import pubsub_v1
from google.cloud import bigquery

PROJECT_ID = "project-29a62e44-5cbf-4d99-b32"
TOPIC_ID   = "race-events"
TOTAL_LAPS = 20

DRIVERS = [
    {"name": "Vergne",   "team": "DS Penske"},
    {"name": "Wehrlein", "team": "Porsche"},
    {"name": "Evans",    "team": "Jaguar TCS"},
    {"name": "Da Costa", "team": "Tag Heuer"},
    {"name": "Cassidy",  "team": "Jaguar TCS"},
    {"name": "Nato",     "team": "Andretti"},
]

def get_current_race_id():
    try:
        client = bigquery.Client()
        result = client.query(
            f"SELECT MAX(race_id) as max_race FROM `{PROJECT_ID}.race_data.race_live`"
        ).result()
        rows = list(result)
        max_race = rows[0]["max_race"]
        return max_race if max_race else 1
    except Exception:
        return 1

def get_starting_lap(race_id):
    try:
        client = bigquery.Client()
        result = client.query(
            f"SELECT MAX(lap) as max_lap FROM `{PROJECT_ID}.race_data.race_live` WHERE race_id = {race_id}"
        ).result()
        rows = list(result)
        max_lap = rows[0]["max_lap"]
        return (max_lap + 1) if max_lap else 1
    except Exception:
        return 1

def cleanup_old_races(current_race_id):
    try:
        client = bigquery.Client()
        client.query(
            f"DELETE FROM `{PROJECT_ID}.race_data.race_live` WHERE race_id < {current_race_id}"
        ).result()
        print(f"Cleaned up races older than race_id {current_race_id}")
    except Exception as e:
        print(f"Cleanup error: {e}")

def generate_lap_event(driver, lap_number, race_id):
    return {
        "driver":      driver["name"],
        "team":        driver["team"],
        "lap":         lap_number,
        "race_id":     race_id,
        "lap_time_ms": random.randint(67500, 70000),
        "position":    0,
        "energy_pct":  round(random.uniform(40.0, 80.0), 1),
        "timestamp":   datetime.now(timezone.utc).isoformat(),
    }

def run_simulator():
    publisher  = pubsub_v1.PublisherClient()
    topic_path = publisher.topic_path(PROJECT_ID, TOPIC_ID)

    race_id = get_current_race_id()
    lap     = get_starting_lap(race_id)

    if lap > TOTAL_LAPS:
        race_id += 1
        lap = 1
        print(f"Race complete — starting race_id {race_id}")
        cleanup_old_races(race_id)

    print(f"Starting race_id {race_id} from lap {lap}")

    while True:
        if lap > TOTAL_LAPS:
            race_id += 1
            lap = 1
            print(f"Race complete — starting race_id {race_id}")
            cleanup_old_races(race_id)

        print(f"\n--- Race {race_id} Lap {lap} ---")
        for i, driver in enumerate(DRIVERS):
            event = generate_lap_event(driver, lap, race_id)
            event["position"] = i + 1
            message = json.dumps(event).encode("utf-8")
            publisher.publish(topic_path, message)
            print(f"Published: {event['driver']} lap {lap}")
            time.sleep(0.5)
        lap += 1
        time.sleep(2)

run_simulator()
