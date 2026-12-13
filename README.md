# HEALTHGRID — Real-Time Healthcare Load Balancing System

[![Live Dashboard](https://img.shields.io/badge/Live%20Dashboard-GitHub%20Pages-10b981?style=for-the-badge&logo=githubpages)](https://jagadeesh257.github.io/healthgrid/)
[![CI](https://github.com/jagadeesh257/healthgrid/actions/workflows/ci.yml/badge.svg)](https://github.com/jagadeesh257/healthgrid/actions/workflows/ci.yml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![Apache Kafka](https://img.shields.io/badge/Apache%20Kafka-3.6-231F20?logo=apachekafka)](https://kafka.apache.org/)
[![Apache Spark](https://img.shields.io/badge/Spark%20Streaming-3.5-E25A1C?logo=apachespark)](https://spark.apache.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql)](https://www.postgresql.org/)
[![HDFS](https://img.shields.io/badge/Apache%20HDFS-3.2-FFCC00)](https://hadoop.apache.org/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react)](https://react.dev/)

> **Public Live Platform (Open to Everyone):** **[https://jagadeesh257.github.io/healthgrid/](https://jagadeesh257.github.io/healthgrid/)**
> Open directly in any browser—no local setup required. Includes the animated **Command Center** (live regional dispatch topology, hospital congestion matrix, interactive Smart Triage & Dispatch engine, emergency alerts, and rolling congestion wave), **Kafka & Spark Stream Monitor**, and **Interactive API & HDFS Explorer**. For full distributed cluster execution, run the included Docker Compose stack (binds openly on `0.0.0.0`).

**HEALTHGRID** is a real-time healthcare load balancing and emergency routing platform built with **Apache Kafka**, **Spark Structured Streaming**, **FastAPI**, **PostgreSQL**, **HDFS**, and a **React** real-time analytics dashboard.

## Key Capabilities

- **Real-Time Streaming Pipeline (`Apache Kafka` + `Spark Streaming`)**: Ingests live patient triage arrivals and hospital capacity telemetry across `patient-arrivals`, `hospital-metrics`, and `emergency-alerts` topics, computing windowed congestion indices and rolling ER wait metrics.
- **Medical Severity Analysis & Smart Hospital Recommendation Engine**: Scores patient vitals (`SpO2`, heart rate, systolic BP, temperature, ESI acuity) and matches clinical specialty requirements against live hospital congestion, ICU bed availability, ER wait times, and Haversine travel distance.
- **FastAPI Backend with PostgreSQL & HDFS Archival**: Persists operational state, routing decisions, and alert workflows in PostgreSQL while archiving raw and windowed analytics batches to HDFS via WebHDFS (`hdfs://namenode:9870`).
- **Emergency Alert Handling**: Detects critical ESI-1/vital-threshold emergencies and hospital diversion surges (`>= 85%` congestion or zero ICU availability), broadcasting instant alerts over WebSockets (`WS /ws/live`) with acknowledgment tracking.
- **Real-Time Analytics Dashboard**: Live operations command center displaying hospital congestion heat/cards, interactive patient triage & hospital routing simulator, emergency alert queue, throughput/load-balance charts, and HDFS/Kafka/Spark pipeline health.

## Architecture

```mermaid
flowchart LR
    P["Patient & Hospital Producers"] -->|Kafka Topics| K["Apache Kafka"]
    K -->|Structured Streaming| S["Apache Spark Streaming"]
    S -->|Windowed Metrics & Alerts| PG["PostgreSQL"]
    S -->|Parquet / JSON Batches| HDFS["Hadoop HDFS"]
    PG --> API["FastAPI Backend + Recommendation Engine"]
    HDFS --> API
    API -->|REST + WebSockets| UI["React Real-Time Dashboard"]
```

## Project Structure

```text
healthgrid/
├── backend/                 # FastAPI app, recommendation engine, alerts, HDFS client, tests
├── streaming/               # Kafka telemetry producer & Spark Structured Streaming job
├── frontend/                # React + Vite real-time analytics dashboard
├── infra/postgres/          # PostgreSQL schema initialization
├── docker-compose.yml       # Full stack: Zookeeper, Kafka, Spark, Postgres, HDFS, API, UI
└── .env.example             # Environment configuration template
```

## Quick Start (Docker Compose)

1. Copy environment variables:
   ```bash
   cp .env.example .env
   ```

2. Launch the entire platform (Kafka, Zookeeper, Spark Master/Worker, PostgreSQL, HDFS NameNode/DataNode, FastAPI Backend, Stream Simulator, and Dashboard):
   ```bash
   docker compose up --build -d
   ```

3. Access the local services (once Docker Compose is running):
   - **Real-Time Analytics Dashboard**: `http://localhost:3000`
   - **FastAPI Swagger Docs**: `http://localhost:8000/docs`
   - **Spark Master UI**: `http://localhost:8080`
   - **HDFS NameNode UI**: `http://localhost:9870`

## Local Development (Without Full Hadoop/Spark Cluster)

You can run the FastAPI backend with an integrated real-time stream simulator (`SIMULATOR_ENABLED=true`) and SQLite fallback (`DATABASE_URL=sqlite:///./healthgrid.db`) for rapid local testing:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Then start the frontend:

```bash
cd frontend
npm install
npm run dev
```

## Running Tests

```bash
cd backend
pytest -v
```
