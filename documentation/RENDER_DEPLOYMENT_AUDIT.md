# Render Deployment Audit Report — Smart Urban Bus (Mysuru Pilot)

**Audit Date:** 2026-12-09  
**Scope:** Existing repository inspection for single-container Docker + Render Web Service + Render PostgreSQL Free deployment.  
**Status:** Phase 1 Audit Complete — awaiting approval before applying source-code/Docker changes.

---

## 1. Current Architecture & Existing Deployment Configuration

| Component | Current State (Verified from Source) |
|---|---|
| **Backend (`backend/app/main.py`)** | FastAPI app with lifespan starting one integrated `sim_manager` loop, `/health`, `/ws/live`, all REST routers, and static SPA serving from `/app/apps/web/dist` when present. |
| **Frontend (`apps/web/`)** | React 19 + Vite + TypeScript + MapLibre GL JS. [api.ts](file:///e:/Job%20%26%20Internship/SMART%20URBAN%20BUS%20%E2%80%93%20MYSURU%20PILOT/apps/web/src/services/api.ts) uses `VITE_API_BASE_URL` if set, `http://localhost:8000` on Vite dev ports (`5173`/`3000`), and `window.location.origin` (plus `wss://.../ws/live` on HTTPS) in same-origin builds. |
| **Backend Dockerfile (`infrastructure/docker/Dockerfile.backend`)** | `python:3.13-slim`, installs `libpq-dev` + `libgeos-dev` + `requirements.txt`, copies `backend`, `services`, `scripts`, `data`. `CMD` automatically runs `alembic upgrade head && python ../scripts/seed_database.py && uvicorn ... --port 8000`. |
| **Web Dockerfile (`infrastructure/docker/Dockerfile.web`)** | `node:22-alpine` -> `nginx:alpine`, bakes `ARG VITE_API_BASE_URL=http://localhost:8000` and `ARG VITE_WS_URL=ws://localhost:8000/ws/live`. |
| **Docker Compose (`docker-compose.yml`)** | Starts 7 services: `postgis/postgis:16-3.4-alpine`, `redis:7-alpine`, `backend`, a **separate** `simulator` container (`Dockerfile.simulator`), `web`, plus optional `osrm` and `sumo` profiles. |
| **Database & Migrations** | SQLAlchemy (`backend/app/database/session.py`) + Alembic (`backend/migrations/`). Uses `psycopg[binary]>=3.2.0` and `geoalchemy2>=0.15.2` with PostgreSQL `Geometry(POINT/LINESTRING, srid=4326)` variants. |

---

## 2. Findings Classification

### A. Confirmed Blockers & Required Modifications

1. **Confirmed — PostgreSQL Driver Prefix (`DATABASE_URL`):**
   - `backend/requirements.txt` installs `psycopg[binary]>=3.2.0` (psycopg v3), not `psycopg2`.
   - Render PostgreSQL provides connection strings starting with `postgres://` or `postgresql://`. Without `+psycopg`, SQLAlchemy attempts to load `psycopg2` and will fail at startup/migration.
   - **Action:** Normalize `postgres://` and `postgresql://` -> `postgresql+psycopg://` in `backend/app/database/session.py` and `backend/migrations/env.py`.

2. **Confirmed — PostGIS Extension Requirement:**
   - `backend/app/models/domain.py` and `backend/migrations/versions/56219d63bd77_initial_schema.py` declare `geoalchemy2.types.Geometry(..., srid=4326)` variants on `'postgresql'` (`bus_stops.location`, `road_segments.geometry`, etc.).
   - **Action:** `CREATE EXTENSION IF NOT EXISTS postgis;` must be executed on the Render PostgreSQL database **before** running `alembic upgrade head` (or verified during DB setup; if Render Free PostgreSQL includes PostGIS, initialize it first).

3. **Confirmed — Render `$PORT` & Single-Container Production Dockerfile:**
   - Existing `Dockerfile.backend` hardcodes `--port 8000` and runs migrations + seeding on every container boot; `Dockerfile.web` bakes `localhost:8000` into Nginx.
   - **Action:** Create `infrastructure/docker/Dockerfile.production` (multi-stage: Stage A Node 22 builds `apps/web/dist` with no localhost URLs; Stage B Python 3.13 copies `dist/` to `/app/apps/web/dist` and starts `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}` with 1 worker).

4. **Confirmed — Duplicate Simulator Prevention:**
   - `docker-compose.yml` runs a separate `simulator` container alongside FastAPI's integrated `sim_manager`.
   - **Action:** Deploy only 1 web service instance (1 Uvicorn worker) with the integrated simulator; do **not** run `services/gps-simulator/gps_simulator.py` or a second replica.

### B. Confirmed Security Issues

5. **Confirmed — Predictable Default Demo Passwords in `scripts/seed_database.py`:**
   - `seed_database.py` creates `admin@mysurusmartbus.in` (`Admin@123`), `operator@mysurusmartbus.in` (`Operator@123`), and `passenger@mysurusmartbus.in` (`Passenger@123`) and runs automatically in `Dockerfile.backend`.
   - **Action:** Separate seeding from container startup; require explicit env-configured credentials (`SEED_ADMIN_PASSWORD`, etc.) or disable default predictable passwords in `APP_ENV=production`.

6. **Confirmed — Default `JWT_SECRET` Fallback in `backend/app/core/config.py`:**
   - `JWT_SECRET` defaults to `"dev-secret-change-in-production-mysuru-pilot-2026"`.
   - **Action:** Set a strong Render-managed `JWT_SECRET` env var and enforce non-default validation when `APP_ENV=production`.

7. **Confirmed — Sensitive/Large Files in Build Context:**
   - Need `.dockerignore` to guarantee `.env`, `.git`, `*.db`, `*.zip`, `node_modules`, `.venv`, and `video-production` / logs are excluded from Docker image layers.

### C. Potential Issues & Dependencies

8. **Potential Issue — Render Free Tier Sleep & Ephemeral Postgres:**
   - Render Free Web Services sleep after ~15 minutes of inactivity (causing ~30–60s cold starts; the in-memory simulation loop pauses while sleeping and resumes on wake).
   - Render Free PostgreSQL databases expire after 30 days and are not permanent production storage.
9. **Potential Issue — External Optional Services (`Redis`, `OSRM`, `SUMO`, `TomTom`, `HERE`, `Firebase`):**
   - **Not required for conference demo:** `REDIS_URL=""`, `TRAFFIC_PROVIDER=simulation`, and optional `TOMTOM_API_KEY`/`HERE_API_KEY`/`FIREBASE_PROJECT_ID` all fall back cleanly to built-in simulation and database/WebSocket delivery.

### D. Requires Testing

10. **Requires Testing — Render PostgreSQL PostGIS Availability & Alembic Upgrade:**
    - Verify `CREATE EXTENSION IF NOT EXISTS postgis;` and `alembic -c backend/alembic.ini upgrade head` on the provisioned Render PostgreSQL Free instance.
11. **Requires Testing — WebSocket (`wss://`) & Container Build:**
    - Verify local `docker build -f infrastructure/docker/Dockerfile.production -t smartbus-production .` and live `wss://<app>.onrender.com/ws/live` after deploy.

### E. Not Applicable (Excluded from Render Production)

12. **Not Applicable:** `Redis`, `OSRM` container, `SUMO` container, Nginx `Dockerfile.web` (replaced by FastAPI same-origin serving), and standalone `Dockerfile.simulator`.

---

## 3. Estimated Resource Requirements (Render Free Plan)

- **Web Service:** 1 × Render Free Web Service (512 MB RAM, 0.1 CPU, 1 Uvicorn worker). Python ML/geo stack (`fastapi`, `uvicorn`, `sqlalchemy`, `geoalchemy2`, `shapely`, `pandas`, `numpy`, `scikit-learn`, `xgboost`) fits in image build; memory usage at runtime should be monitored under 512 MB.
- **Database:** 1 × Render Free PostgreSQL instance (1 GB storage, low connection limit -> use small SQLAlchemy `pool_size=3, max_overflow=2`).
