# Data Sources, Provenance & Audit Report

## 1. Provenance Categories
Every geographical and operational record carries an explicit `source_type` and `simulation_flag` (or `verification_status`):

| Source Type | Badge / UI Label | Description |
|---|---|---|
| `OSM` | `OSM DATA` | OpenStreetMap road network, intersections, and mapped bus stops (ODbL attribution). |
| `OFFICIAL_TRANSIT` | `LIVE / OFFICIAL` | Verified transit operator data (reserved for future KSRTC integration). |
| `EXTERNAL_TRAFFIC_API` | `EXTERNAL DATA` | Live traffic flow/incidents from TomTom or HERE when API keys are configured. |
| `OPERATOR_REPORTED` | `MANUAL DATA` | Incidents or routes created/verified by an authenticated transport operator. |
| `SIMULATED_GPS` | `SIMULATED DATA` | Telemetry produced by the distance-interpolated GPS simulator. |
| `SIMULATED_TRAFFIC` | `SIMULATED DATA` | Congestion/blockage events produced by the traffic simulator or demo controller. |
| `MANUAL_DEMO_DATA` | `DEMO DATA` | Curated pilot routes, stops, and fleet IDs (`MY-R01`..`MY-R03`, `MY-101`..`MY-105`). |

## 2. Audit of External Transit & Traffic Leads

### 2.1 `reclaimchennai/India_GTFS`
- **Status:** Audited. Organized by `<state>/<city>/<feed>.zip`.
- **Mysuru Findings:** Contains regional `karnataka/ksrtc` (intercity/regional) and some urban feeds (e.g., `udupi`), but **no dedicated, verified up-to-date Mysuru City Bus GTFS feed**.
- **Decision:** Do not fabricate official schedules from missing GTFS data. Use curated demonstration routes anchored to real Mysuru OSM road geometry.

### 2.2 `s8sachin/mysore_city_bus`
- **Status:** Audited. Community Ruby-on-Rails repository containing scraped historical KSRTC Mysuru stop/route CSVs (`db/master_data/bus_routes.csv`).
- **Mysuru Findings:** Unverified historical scrape without authoritative GPS geometry, live schedule guarantees, or explicit official redistribution license for real-time operations.
- **Decision:** Treated as conceptual reference only; pilot routes and stop coordinates are sourced directly from verified Mysuru OpenStreetMap/OSRM queries and marked `MANUAL_DEMO_DATA` / `OSM`.

### 2.3 External Traffic APIs (TomTom & HERE)
- **TomTom Traffic API:** Covers India including Mysuru arterial roads; free developer tier (~2,500 non-tile req/day, 5 QPS), pay-as-you-grow thereafter. Requires `TOMTOM_API_KEY`.
- **HERE Traffic API:** Covers India including Mysuru major corridors; freemium pool available, ~429 rate limits on free tier. Requires `HERE_API_KEY`.
- **Decision:** Implemented behind a clean `TrafficProvider` adapter (`services/traffic-simulator/providers.py`). Automatically falls back to `SimulatedTrafficProvider` when keys are unset.

## 3. OpenStreetMap Attribution
Map tiles and road/stop data use OpenStreetMap contributors (`© OpenStreetMap contributors`, ODbL). MapLibre GL JS displays visible attribution on all map views.
