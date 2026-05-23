from google.cloud import bigquery

client = bigquery.Client()
TABLE  = "project-29a62e44-5cbf-4d99-b32.race_data.race_live"

def get_leader() -> dict:
    query = f"""
        SELECT driver, team, position, lap_time_ms, energy_pct
        FROM `{TABLE}`
        WHERE race_id = (SELECT MAX(race_id) FROM `{TABLE}`)
        ORDER BY lap DESC, position ASC
        LIMIT 1
    """
    try:
        results = client.query(query).result()
        row = list(results)[0]
        return dict(row)
    except Exception as e:
        print(f"BigQuery error: {e}")
        return {"error": str(e)}

def get_lowest_energy() -> dict:
    query = f"""
        SELECT driver, team, energy_pct
        FROM `{TABLE}`
        WHERE race_id = (SELECT MAX(race_id) FROM `{TABLE}`)
        ORDER BY lap DESC, energy_pct ASC
        LIMIT 1
    """
    results = client.query(query).result()
    row = list(results)[0]
    return dict(row)

def get_driver_status(driver_name: str) -> dict:
    query = f"""
        SELECT driver, team, lap, position, lap_time_ms, energy_pct
        FROM `{TABLE}`
        WHERE race_id = (SELECT MAX(race_id) FROM `{TABLE}`)
        AND driver = '{driver_name}'
        ORDER BY lap DESC
        LIMIT 1
    """
    results = client.query(query).result()
    rows = list(results)
    if not rows:
        return {"error": f"Driver {driver_name} not found"}
    return dict(rows[0])

def get_race_summary() -> list:
    query = f"""
        SELECT driver, team, position, lap, lap_time_ms, energy_pct
        FROM `{TABLE}`
        WHERE race_id = (SELECT MAX(race_id) FROM `{TABLE}`)
        AND lap = (
            SELECT MAX(lap) FROM `{TABLE}`
            WHERE race_id = (SELECT MAX(race_id) FROM `{TABLE}`)
            GROUP BY lap
            HAVING COUNT(DISTINCT driver) = 6
            ORDER BY MAX(lap) DESC
            LIMIT 1
        )
        ORDER BY position ASC
        LIMIT 6
    """
    results = client.query(query).result()
    return [dict(row) for row in results]

def get_recent_events() -> list:
    query = f"""
        SELECT driver, position, lap, energy_pct, lap_time_ms, timestamp
        FROM `{TABLE}`
        WHERE race_id = (SELECT MAX(race_id) FROM `{TABLE}`)
        AND lap >= (SELECT MAX(lap) - 2 FROM `{TABLE}` WHERE race_id = (SELECT MAX(race_id) FROM `{TABLE}`))
        ORDER BY timestamp DESC
        LIMIT 20
    """
    results = client.query(query).result()
    rows = [dict(row) for row in results]

    events = []
    seen = set()

    for row in rows:
        driver  = row["driver"]
        lap     = row["lap"]
        energy  = row["energy_pct"]
        pos     = row["position"]
        lap_time = row["lap_time_ms"]

        if energy < 50 and f"nrg-{driver}" not in seen:
            events.append({
                "tag":       "NRG",
                "text":      f"{driver} energy warning — {energy}% remaining",
                "timestamp": str(row["timestamp"])
            })
            seen.add(f"nrg-{driver}")

        if pos == 1 and f"lap-{lap}" not in seen:
            events.append({
                "tag":       "LAP",
                "text":      f"Lap {lap} leader: {driver} — {lap_time}ms",
                "timestamp": str(row["timestamp"])
            })
            seen.add(f"lap-{lap}")

    return events[:10]
