from google.cloud import pubsub_v1
import json
from google.cloud import bigquery

PROJECT_ID       = "project-29a62e44-5cbf-4d99-b32"
SUBSCRIPTION_ID  = "race-event-sub"
TABLE_ID = "project-29a62e44-5cbf-4d99-b32.race_data.race_live"
bq_client = bigquery.Client()

def callback(message):
    data = message.data.decode("utf-8")
    event = json.loads(data)

    row = {
        "driver":      event["driver"],
        "team":        event["team"],
        "lap":         event["lap"],
        "race_id":     event["race_id"],
        "lap_time_ms": event["lap_time_ms"],
        "position":    event["position"],
        "energy_pct":  event["energy_pct"],
        "timestamp":   event["timestamp"],
    }

    errors = bq_client.insert_rows_json(TABLE_ID, [row])

    if errors:
        print(f"BigQuery error: {errors}")
    else:
        print(f"Written: {row['driver']} | Lap {row['lap']} | Position {row['position']}")
        
    message.ack()

subscriber    = pubsub_v1.SubscriberClient()
sub_path      = subscriber.subscription_path(PROJECT_ID, SUBSCRIPTION_ID)
streaming_pull = subscriber.subscribe(sub_path, callback=callback)

print("Listening for messages...")
streaming_pull.result()
