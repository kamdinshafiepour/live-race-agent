# Live Race Agent

A real-time AI data pipeline that answers natural language questions about a live motorsport race as it happens.

This is Project 3 in a series — building on the AI agent concepts from [RaceAI](https://github.com/KamdinShafiepour/raceai) (Project 1) and the Google Cloud infrastructure from [RaceAI GCP](https://github.com/KamdinShafiepour/raceai-gcp) (Project 2). Where the previous projects worked with historical data, this one operates on a live stream of race events in real time.

**Live demo:** [https://app-626375775425.europe-west1.run.app](https://app-626375775425.europe-west1.run.app)

**Note:** The simulator and subscriber run as Cloud Run Jobs with a 1-hour timeout. If the leaderboard appears empty, the pipeline jobs may need restarting. The UI and AI agent remain live at all times.

![Live Race Agent](assets/screenshot.png)

---

## What it does

A race simulator continuously publishes lap events — times, positions, energy levels — to Google Cloud Pub/Sub. A subscriber picks them up and writes them to BigQuery in real time. An AI agent sits on top, answering questions about the live data through a set of BigQuery-backed MCP tools.

Ask it things like:
- *"Who is currently leading?"*
- *"Which driver has the lowest energy?"*
- *"Give me the full race summary"*
- *"What is Vergne's current status?"*

The leaderboard and event stream update automatically every 3 seconds. The AI agent answers in plain English using live data from BigQuery.

---

## Architecture

```
Race Simulator
      │  publishes JSON events
      ▼
Google Cloud Pub/Sub
      │  delivers to subscriber
      ▼
Subscriber → BigQuery (race_data.race_live)
                    │
                    ├── /leaderboard  (direct query, no AI)
                    ├── /events       (direct query, no AI)
                    │
                    └── MCP Server → AI Agent → /chat
```

The leaderboard and event stream query BigQuery directly on a 3-second polling interval. The AI agent goes through an MCP server that exposes BigQuery as callable tools — the same agent loop architecture from Projects 1 and 2, now connected to a live data source.

---

## Stack

| Layer | Technology |
|-------|-----------|
| Event streaming | Google Cloud Pub/Sub |
| Data warehouse | Google BigQuery |
| AI model | Gemini 2.5 Flash (google-genai) |
| Tools layer | FastMCP (MCP server) |
| Web server | FastAPI + Uvicorn |
| Deployment | Google Cloud Run |
| Container registry | Google Container Registry |

---

## Project structure

```
live-race-agent/
├── pipeline/
│   ├── simulator.py      ← generates and publishes live race events
│   └── subscriber.py     ← reads from Pub/Sub, writes rows to BigQuery
├── agent/
│   ├── bigquery_tools.py ← SQL query functions (get_leader, get_race_summary, etc.)
│   ├── mcp_server.py     ← wraps bigquery_tools as MCP tools for the AI agent
│   ├── app.py            ← FastAPI server — /leaderboard, /events, /chat endpoints
│   └── agent.py          ← terminal chatbot for local testing
├── static/
│   └── index.html        ← frontend UI
├── docker/
│   ├── Dockerfile.simulator
│   ├── Dockerfile.subscriber
│   ├── Dockerfile.mcp
│   └── Dockerfile.app
├── requirements/
│   ├── requirements-simulator.txt
│   ├── requirements-subscriber.txt
│   └── requirements-app.txt
└── start.py              ← uvicorn launcher
```

---

## How to run locally

### Prerequisites
- Python 3.11+
- Google Cloud SDK authenticated (`gcloud auth application-default login`)
- A GCP project with Pub/Sub and BigQuery enabled
- A Gemini API key

### Setup

```bash
git clone https://github.com/KamdinShafiepour/live-race-agent
cd live-race-agent
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements/requirements-app.txt
pip install -r requirements/requirements-simulator.txt
```

Create a `.env` file:
```
GEMINI_API_KEY=your_key_here
MCP_URL=http://localhost:8000/sse
```

### GCP setup

```bash
# Set your project
gcloud config set project YOUR_PROJECT_ID

# Enable APIs
gcloud services enable pubsub.googleapis.com bigquery.googleapis.com

# Create Pub/Sub topic and subscription
gcloud pubsub topics create race-events
gcloud pubsub subscriptions create race-event-sub --topic=race-events

# Create BigQuery dataset and table
bq --location=EU mk race_data
bq mk --table race_data.race_live \
  driver:STRING,team:STRING,lap:INTEGER,race_id:INTEGER,\
  lap_time_ms:INTEGER,position:INTEGER,energy_pct:FLOAT,timestamp:TIMESTAMP
```

### Run

Open four terminals from the project root:

```bash
# Terminal 1 — publish race events
python -m pipeline.simulator

# Terminal 2 — write events to BigQuery
python -m pipeline.subscriber

# Terminal 3 — start MCP server
python -m agent.mcp_server

# Terminal 4 — start the app
python start.py
```

Open `http://localhost:8080`

---

## How to deploy to GCP

### Build and push Docker images

```bash
docker build -f docker/Dockerfile.simulator -t gcr.io/YOUR_PROJECT_ID/simulator .
docker push gcr.io/YOUR_PROJECT_ID/simulator

docker build -f docker/Dockerfile.subscriber -t gcr.io/YOUR_PROJECT_ID/subscriber .
docker push gcr.io/YOUR_PROJECT_ID/subscriber

docker build -f docker/Dockerfile.mcp -t gcr.io/YOUR_PROJECT_ID/mcp-server .
docker push gcr.io/YOUR_PROJECT_ID/mcp-server

docker build -f docker/Dockerfile.app -t gcr.io/YOUR_PROJECT_ID/app .
docker push gcr.io/YOUR_PROJECT_ID/app
```

### Deploy

```bash
# Subscriber and simulator run as Cloud Run Jobs (no HTTP server needed)
gcloud run jobs create subscriber --image gcr.io/YOUR_PROJECT_ID/subscriber --region europe-west1 --set-env-vars PROJECT_ID=YOUR_PROJECT_ID,SUBSCRIPTION_ID=race-event-sub --task-timeout 3600
gcloud run jobs execute subscriber --region europe-west1

gcloud run jobs create simulator --image gcr.io/YOUR_PROJECT_ID/simulator --region europe-west1 --set-env-vars PROJECT_ID=YOUR_PROJECT_ID,TOPIC_ID=race-events --task-timeout 3600
gcloud run jobs execute simulator --region europe-west1

# MCP server runs as a Service with min-instances 1 (always on for SSE)
gcloud run deploy mcp-server --image gcr.io/YOUR_PROJECT_ID/mcp-server --region europe-west1 --no-allow-unauthenticated --min-instances 1 --set-env-vars FASTMCP_HOST=0.0.0.0
gcloud run services add-iam-policy-binding mcp-server --region europe-west1 --member="allUsers" --role="roles/run.invoker"

# App service
gcloud run deploy app --image gcr.io/YOUR_PROJECT_ID/app --region europe-west1 --allow-unauthenticated --set-env-vars MCP_URL=https://YOUR_MCP_URL/sse --set-secrets GEMINI_API_KEY=GEMINI_API_KEY:latest --port 8080
```

### IAM permissions (service account)

```bash
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:YOUR_PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/pubsub.publisher"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:YOUR_PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/pubsub.subscriber"

gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:YOUR_PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/bigquery.dataEditor"

# Required for running SQL queries — easy to miss
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:YOUR_PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/bigquery.jobUser"
```

### Before each demo

Cloud Run Jobs time out after 1 hour. Re-execute before demoing:

```bash
gcloud run jobs execute simulator --region europe-west1
gcloud run jobs execute subscriber --region europe-west1
```

---

## Portfolio series

| Project | Stack | Data |
|---------|-------|------|
| [RaceAI](https://github.com/KamdinShafiepour/raceai) | Claude API, FastF1, Streamlit | Historical F1 |
| [RaceAI GCP](https://github.com/KamdinShafiepour/raceai-gcp) | Gemini, MCP, Cloud Run, Docker | Historical F1 |
| Live Race Agent *(this project)* | Gemini, Pub/Sub, BigQuery, Cloud Run | Live (simulated) |