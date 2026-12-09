# System Architecture – Smart Urban Bus (Mysuru Pilot)

## 1. High-Level Modular Monorepo Architecture

```
+-----------------------------------------------------------------------+
|                        EXTERNAL & OPEN DATA                           |
|  OpenStreetMap (Overpass) | OSRM Routing | Optional TomTom/HERE APIs  |
+-----------------------------------+-----------------------------------+
                                    |
                                    v
+-----------------------------------------------------------------------+
|                       SIMULATION & ML ENGINES                         |
|  GPS Simulator (Distance-Interpolated) | Traffic Simulator (Segments) |
|  ETA Baseline + Traffic-Adjusted Engine | ML Pipeline (RF / XGBoost)  |
+-----------------------------------+-----------------------------------+
                                    |
                                    v
+-----------------------------------------------------------------------+
|                     CENTRAL FASTAPI BACKEND                           |
|  Auth (JWT/RBAC) | Fleet/Route/Stop APIs | Telemetry Ingestion        |
|  Traffic & Delay Detection | Notification Deduplication & FCM         |
|  WebSocket Hub (/ws/live) | Conference Demo Controller                |
+-----------+-----------------------------------------------+-----------+
            |                                               |
            v                                               v
+-------------------------------+           +---------------------------+
|      DATA & CACHE LAYER       |           |     CLIENT INTERFACES     |
|  PostgreSQL + PostGIS (Prod)  |           |  1. Public Web + MapLibre |
|  SQLite Spatial Fallback (Dev)|           |  2. Operator Dashboard    |
|  Redis Pub/Sub (Optional)     |           |  3. Expo React Native App |
+-------------------------------+           +---------------------------+
```

## 2. Technology Stack
- **Web Application (`apps/web`):** React 19, TypeScript, Vite, Tailwind CSS, MapLibre GL JS, Vitest + React Testing Library.
- **Passenger Mobile App (`apps/mobile`):** React Native, Expo, TypeScript, Expo Router / React Navigation, Expo Notifications (FCM compatible).
- **Backend (`backend`):** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PyJWT, bcrypt, Pytest.
- **Database:** PostgreSQL 16 + PostGIS 3.4 in Docker/production; SQLite local fallback for zero-dependency development & CI testing.
- **Simulation & Data (`services/`, `scripts/`):** Python distance-based geodesic GPS simulator along GeoJSON/OSRM road polylines, segment-based traffic simulator, optional SUMO/TraCI adapter, Scikit-learn/XGBoost offline training & evaluation pipeline.
- **Real-Time & Push:** Native FastAPI WebSockets (`/ws/live`) with sequence/snapshot recovery on reconnect; Firebase Cloud Messaging (FCM HTTP v1 / Admin SDK) with local notification log fallback when credentials are absent.

## 3. Authoritative State & Real-Time Flow
1. The **GPS Simulator** (or future physical AVL/GPS hardware) posts telemetry (`POST /api/telemetry/gps`) with coordinate bounds, speed, heading, timestamp, and `source_type`.
2. **Backend Ingestion** validates payload, writes to `gps_locations` (historical), updates `live_bus_status` (hot operational state), recalculates stop ETAs via the **ETA Engine**, checks the **Delay Detection** threshold (`ETA_DELAY_THRESHOLD`, default 300s), and triggers deduplicated **FCM / WebSocket** alerts.
3. **WebSocket Hub** broadcasts typed envelopes (`bus.location.updated`, `bus.eta.updated`, `traffic.event.created`, `bus.delay.detected`, `notification.created`, etc.).
4. **Clients** never invent bus coordinates locally; on WebSocket reconnect they re-fetch REST state snapshots to avoid stale drift.
