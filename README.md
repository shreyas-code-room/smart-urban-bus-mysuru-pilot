# Smart Urban Bus – Mysuru Pilot

An integrated, full-stack intelligent public transportation platform for **Mysuru, Karnataka, India** connecting a **React + TypeScript + MapLibre GL JS** public website & operator console, a **React Native (Expo) Android/iOS** passenger mobile app, a **FastAPI** backend with **WebSockets (`/ws/live`)**, **PostgreSQL/PostGIS** (with zero-dependency SQLite fallback), **OSRM/OpenStreetMap** Mysuru road routing, distance-interpolated **GPS & Traffic simulation**, **ETA prediction**, and **Firebase Cloud Messaging (FCM)** notifications.

---

## Repository Structure

```
├── apps/
│   ├── web/            # Public website, MapLibre live map, Operator Dashboard & Demo UI
│   └── mobile/         # React Native (Expo) passenger mobile application (9 screens + FCM)
├── backend/            # FastAPI backend, SQLAlchemy models, Alembic migrations, Pytest
├── services/
│   ├── gps-simulator/      # Standalone route-following GPS simulator
│   ├── traffic-simulator/  # Traffic provider adapter (TomTom / HERE / Simulation) & CLI
│   └── eta-engine/         # Offline Scikit-learn & XGBoost ETA benchmark pipeline
├── data/
│   ├── osm/            # Mysuru OpenStreetMap extract & road segments
│   ├── routes/         # Verified OSRM Mysuru demonstration routes (MY-R01..MY-R03)
│   ├── stops/          # Curated Mysuru bus stops anchored to road geometry
│   └── processed/      # ML evaluation report
├── infrastructure/
│   ├── docker/         # Backend, Simulator, Web Dockerfiles & Nginx config
│   └── database/       # PostGIS initialization SQL
├── documentation/      # Architecture, DB, API, Data Sources, Conference Demo & Deployment docs
├── scripts/            # OSM download/process, DB seeding, demo runner, setup scripts
├── docker-compose.yml
└── .env.example
```

---

## Quick Start (Local Development – Windows / macOS / Linux)

### 1. Configure Environment
```bash
cp .env.example .env
```

### 2. Backend Setup, Migrations & Seed Data
```bash
# Windows PowerShell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# Apply Alembic migrations
cd backend
.\..\backend\.venv\Scripts\alembic.exe upgrade head
cd ..

# (Optional) Re-download Mysuru OSM + OSRM geometries
backend\.venv\Scripts\python.exe scripts\download_osm.py
backend\.venv\Scripts\python.exe scripts\process_osm.py

# Seed Mysuru pilot routes, stops, buses (MY-101..MY-105), and demo accounts
backend\.venv\Scripts\python.exe scripts\seed_database.py

# Start FastAPI backend + integrated GPS/Traffic simulation loop
$env:PYTHONPATH = "$PWD\backend"
backend\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --reload
```
Open API docs at `http://localhost:8000/docs`.

### 3. Web Application (`apps/web`)
```bash
cd apps/web
npm install
npm run dev
```
Open `http://localhost:5173`.

### 4. Passenger Mobile App (`apps/mobile`)
```bash
cd apps/mobile
npm install
npx expo start
```
Press `a` to launch on an Android Emulator (`http://10.0.2.2:8000` is preconfigured for Android Emulator).

---

## Quick Start (Full Docker Stack with PostgreSQL + PostGIS + Redis)

1. Copy `.env.example` to `.env` and set `DATABASE_URL=postgresql+psycopg://smartbus:smartbus_dev_pass@postgres:5432/smart_urban_bus`.
2. Start the stack:
```bash
docker compose up --build -d
```
3. Optional OSRM local routing container:
```bash
docker compose --profile osrm up -d
```

---

## Demo Accounts (Development / Conference Seed)

| Role | Email | Password |
|---|---|---|
| Admin | `admin@mysurusmartbus.in` | `Admin@123` |
| Operator | `operator@mysurusmartbus.in` | `Operator@123` |
| Passenger | `passenger@mysurusmartbus.in` | `Passenger@123` |

---

## Running Automated Tests

```bash
# Backend Pytest (Auth, RBAC, GPS ingestion, Traffic E2E, Notifications, WebSockets)
backend\.venv\Scripts\pytest.exe backend\tests\test_platform.py -v

# Web Frontend Vitest
cd apps/web && npm test

# Offline ML ETA Benchmark
backend\.venv\Scripts\python.exe services\eta-engine\train_ml.py
```

---

## Data Transparency & Attribution
- Map data & road geometry: `© OpenStreetMap contributors (ODbL)` via Overpass API and OSRM.
- Pilot route codes (`MY-R01`, `MY-R02`, `MY-R03`) and fleet IDs (`MY-101`–`MY-105`) are **virtual demonstration data** running on real Mysuru roads, not official KSRTC live schedules.
- External traffic APIs (TomTom/HERE) and Firebase Cloud Messaging (FCM) fall back automatically to local simulation and database notification logs when keys are not configured.
