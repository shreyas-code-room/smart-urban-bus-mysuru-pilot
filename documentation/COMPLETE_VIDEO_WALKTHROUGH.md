# Smart Urban Bus – Mysuru Pilot: Complete Project & Video Walkthrough Guide

> **Purpose:** Use this document as your complete reference and video narration script to walk through every page, every feature, the backend architecture, and the live conference scenarios of the **Smart Urban Bus – Mysuru Pilot** platform.

---

## 1. Project Overview (Video Intro Script)

**What we built:**  
The **Smart Urban Bus – Mysuru Pilot** is an integrated Intelligent Transport System (ITS) simulation and monitoring platform designed for Mysuru, Karnataka. It connects:
1. **Live Fleet & GPS Tracking** (5 virtual buses `MY-101`–`MY-105` moving along 3 OpenStreetMap/OSRM Mysuru corridors `MY-R01`–`MY-R03` with 15 stops).
2. **Traffic-Aware ETA Prediction** (comparing free-flow reference ETA vs live traffic-adjusted ETA).
3. **Event-Driven Passenger Notifications** (delay, congestion, blockage, and recovery alerts via WebSocket + database + optional FCM).
4. **Central Intelligent Transport Control Centre** (unified operations hub for Fleet GPS, ADAS Safety, V2I Transit Signal Priority, and Dynamic EV Charging).
5. **Conference Demonstration Console** (9 one-click live scenarios + real-time telemetry monitor).

**Important Transparency Rule:**  
All telemetry, ADAS alerts, V2I signal priority requests, and EV charging sessions in this pilot are **software simulations** explicitly labeled with provenance tags (`SIMULATED_GPS`, `SIMULATED_TRAFFIC`, `SIMULATED_ADAS`, `SIMULATED_V2I`, `SIMULATED_EV`, `OSM`). They are not official KSRTC live schedules or physical hardware feeds, though the architecture is ready for real hardware/GTFS integration.

---

## 2. Technology Stack & Architecture

| Layer | Technology |
|---|---|
| **Web Frontend** | React 19, TypeScript, Vite, Tailwind CSS, MapLibre GL JS (OpenStreetMap tiles) |
| **Mobile App** | React Native, Expo (`apps/mobile`) |
| **Backend API** | FastAPI (Python 3.13), SQLAlchemy ORM, Alembic Migrations |
| **Database** | SQLite (`data/smart_urban_bus.db` for local pilot) / PostgreSQL + PostGIS (production) |
| **Real-Time Transport** | FastAPI WebSockets (`/ws/live`) with automatic reconnect & state resync |
| **Routing & Geography** | OpenStreetMap (ODbL) + OSRM-derived corridor geometries |

### How Real-Time Updates Flow (Every Tick)
1. **Single Background Simulator** (`backend/app/services/simulation_manager.py`): Runs every `GPS_UPDATE_INTERVAL` (default `15` seconds; speed multiplier configurable `1x`, `2x`, `5x`).
2. **Telemetry & Subsystems**:
   - Advances each active bus along its corridor geometry, records `BusLocation` telemetry (`source_type=SIMULATED_GPS`, `simulation_flag=true`), and updates latest bus position.
   - Evaluates traffic segments and recalculates stop ETAs (`eta_service.py`).
   - Evaluates **V2I junction proximity** (`v2i_simulation.py`) and **EV battery drain / opportunity charging** (`ev_charging_simulation.py`).
   - Triggers **event-driven passenger notifications** (with `NOTIFICATION_COOLDOWN=600s` deduplication so passengers are not spammed every 15 seconds).
3. **WebSocket Broadcast** (`event_bus.py` + `ws_manager`): Pushes `bus.location.updated`, `bus.eta.updated`, `bus.status.changed`, `traffic.event.*`, `adas.*`, `v2i.*`, `ev.*`, and `notification.created` directly to connected web and mobile clients.
4. **Smooth UI Rendering**: Map markers smoothly interpolate (`requestAnimationFrame`) between coordinates rather than teleporting, and Control Centre / Live Map rely on WebSocket push with fallback polling only when disconnected.

---

## 3. Complete Website Walkthrough (Page by Page)

Below is the exact walkthrough order for your video, covering every route in `apps/web/src/App.tsx`.

### Page 1: Live Map (`/` and `/tracking`) — `LiveTrackingPage.tsx`
**What to show on screen:**
- **Top Signed-In Banner** *(appears when logged in)*: Shows the user's name & role (`PASSENGER`, `OPERATOR`, or `ADMIN`), their latest live WebSocket alert, and quick shortcuts (`My Routes & ETA`, plus `Control Centre` and `Operator Console` for staff).
- **Filter & Live Status Bar**: Route filter pills (`All Routes`, `MY-R01`, `MY-R02`, `MY-R03`), search box (search by bus code, name, or next stop), and live WebSocket connection badge (`Live` / `Reconnecting` + tick counter).
- **Interactive Mysuru Map (`MysuruMap.tsx`)**:
  - Color-coded route polylines (`MY-R01` Teal, `MY-R02` Blue, `MY-R03` Purple).
  - Bus stop markers (click any stop to inspect approaching buses & ETAs).
  - Live moving bus pills (`MY-101`–`MY-105`) colored by traffic/operational status (`Teal` = Normal, `Amber` = Moderate, `Red` = Heavy/Blocked, `Slate` = Stale GPS).
- **Side Inspection Panel**: Click any bus or stop to view live speed, heading, next stop, traffic delay, and data provenance badge.

**What to say:**  
> *"This is our public Live Map landing page. Passengers can filter by corridor, click any bus or stop on the Mysuru OpenStreetMap, and watch buses move smoothly in real time via our FastAPI WebSocket stream."*

---

### Page 2: Routes & ETA (`/routes` and `/prediction`) — `RoutesEtaPage.tsx`
**What to show on screen:**
- **Search Bar**: Filter routes and stops instantaneously.
- **Corridor Cards**:
  - `MY-R01`: City Bus Stand – Hebbal
  - `MY-R02`: City Bus Stand – Vijayanagar
  - `MY-R03`: City Bus Stand – Infosys Campus
- **Stop Timeline & ETA Comparison**:
  - Select a route and an active bus to view ordered stops along the corridor.
  - Compares **Reference (Free-Flow) ETA** vs **Traffic-Adjusted ETA** bar-by-bar, showing exact delay impact in minutes/seconds.
- **Prediction Analytics Summary**: Displays corridor-level accuracy/delay metrics from `/api/prediction/analytics`.

**What to say:**  
> *"On Routes & ETA, passengers see every stop on a corridor and compare free-flow reference arrival times against live traffic-adjusted ETAs."*

---

### Page 3: Central Control Centre (`/control-centre`) — `ControlCentrePage.tsx`
**What to show on screen:**
- **Header & Role Controls**: Shows `Live Control Stream` WebSocket status and an `Unlock Controls (Admin)` button if not yet signed in as Operator/Admin.
- **6 Live KPI Cards**:
  1. `Active Buses` (`active / total`)
  2. `Delayed / Stale`
  3. `Traffic Incidents`
  4. `ADAS Alerts`
  5. `V2I Requests / Approved`
  6. `EV Avg Battery % / Active Sessions`
- **4 Operational Tabs**:
  1. **Unified Event Feed**: Real-time chronological stream of all subsystem events (`GPS`, `TRAFFIC`, `ADAS`, `V2I`, `EV`) with severity and simulation provenance tags.
  2. **ADAS Safety**: Lists active/resolved on-board safety alerts (e.g., Pedestrian Warning, Forward Collision, Driver Drowsiness) + admin buttons to **Trigger ADAS Event** or **Resolve** alerts.
  3. **V2I & Signal Priority**: Shows Mysuru smart junctions (`JNC-01` K.R. Circle, `JNC-02` Jayalakshmipuram, `JNC-03` Hebbal Ring Road, `JNC-04` Infosys Gate) with current signal phases (`GREEN`, `PRIORITY_GREEN`, `RED`), pending TSP requests, **Simulate TSP Request**, and **Approve / Reject** operator controls.
  4. **Dynamic EV Charging**: Shows battery State-of-Charge (SoC %) for `MY-101`–`MY-105`, opportunity charging zones (`CZ-CBS-01`, `CZ-HBL-01`, `CZ-INF-01`), active/completed charging sessions, and a **Simulate Charging Session** trigger.

**What to say:**  
> *"The Central Control Centre unifies all smart-corridor subsystems in one screen—Fleet, ADAS safety alerts, V2I Transit Signal Priority at Mysuru junctions, and Dynamic EV Opportunity Charging—all streaming live over WebSockets."*

---

### Page 4: Traffic & Conference Demo (`/demo` and `/traffic`) — `TrafficDemoPage.tsx`
**What to show on screen:**
- **Simulation Monitor Card**: Displays simulation status (`RUNNING`/`PAUSED`), configured `GPS_UPDATE_INTERVAL` (`15s`), `last_update_at`, `next_expected_update_at`, active simulated bus count, WebSocket status, and traffic provider (`simulation`).
- **9 One-Click Conference Scenarios** (grouped cleanly for live presentations):
  1. `1. Normal Movement` — Resets fleet on corridors with 15s updates.
  2. `2. Heavy Congestion` — Slows `MY-102` on `MY-R02`, raises ETA, alerts passengers.
  3. `3. Road Blockage` — Blocks segment, halts `MY-102`, sends diversion alert.
  4. `4. Traffic Recovery` — Clears incidents, restores speed, sends recovery alert.
  5. `5. GPS Disconnection` — Stops telemetry for `MY-102`; marked `STALE` after 45s.
  6. `6. ADAS Safety Alert` — Simulates pedestrian detection on `MY-101`.
  7. `7. V2I Signal Priority` — `MY-102` requests TSP at Mysuru junction; signal phase switches.
  8. `8. EV Charging Zone` — `MY-104` enters opportunity charging zone; battery SoC climbs.
  9. `9. Integrated Smart Corridor` — Runs GPS + Congestion + ADAS + V2I Priority + EV Charging together.
- **Conference Map + GPS Telemetry Activity Table**: Shows the most recent 20–30 backend-verified GPS updates (`timestamp`, `bus_code`, `route_code`, `lat/lng`, `speed`, `SIMULATED_GPS`, `PROCESSED`).

**What to say:**  
> *"This `/demo` console is built specifically for live conference presentations. With one click we can inject congestion, road blockages, GPS dropouts, ADAS alerts, V2I green-wave priority, or EV charging—and immediately see the telemetry table, map, Control Centre, and passenger alerts react."*

---

### Page 5: Operator Console (`/operator`) — `OperatorDashboardPage.tsx`
*(Requires `admin` or `operator` sign-in)*  
**What to show on screen:**
- **7 Management Tabs**:
  1. `Fleet`: View all buses and register/manage virtual buses.
  2. `Traffic`: Manually report `MODERATE`, `HEAVY`, or `BLOCKED` road incidents on any Mysuru road segment and resolve them.
  3. `Simulation`: Pause/Resume simulator, change speed multiplier (`1x`, `2x`, `5x`), or reset simulation.
  4. `Notifications`: Broadcast `[DEMO SIMULATION]` announcements to all riders or a specific route.
  5. `Routes`: Inspect corridor stops and route geometry.
  6. `Analytics`: Route-level delay and operational metrics.
  7. `Data Sources`: Provenance audit showing `OSM`, `OSRM`, `SIMULATED_GPS`, and structured import jobs.

---

### Page 6: Sign In (`/login`) — `LoginPage.tsx`
**What to show on screen:**
- Role-based authentication form with one-click Pilot Demo Credential buttons (`Admin`, `Operator`, `Passenger`).
- **Post-login behavior**:
  - `admin` / `operator` -> redirects to `/operator` and unlocks Control Centre + Demo scenario triggers.
  - `passenger` -> redirects to `/tracking` with the personalized **Signed-in Live Alert Banner** active.

---

### Pages 7–9: Informational & Architecture Pages
- **Project Overview (`/overview`) — `HomePage.tsx`**: Executive summary, live fleet/route counts, and platform value proposition.
- **ITS & EV Concept (`/technology`) — `TechnologyPage.tsx`**: Explains AEBS, Driver Drowsiness, Blind-Spot/VRU protection, V2I RSUs, TSP, Smart Bus Stop PIS boards, and proposed Opportunity EV Charging.
- **Data Provenance (`/about`) — `AboutPage.tsx`**: Explains OpenStreetMap (ODbL), OSRM routing, strict provenance tagging, and non-fabrication guarantees.

---

## 4. Recommended 5-Minute Conference Demo Video Flow

1. **0:00 – 0:45 | Intro (`/overview` & `/about`)**: Introduce Smart Urban Bus – Mysuru Pilot, open-map foundation, and transparent simulation labeling.
2. **0:45 – 1:45 | Public Rider Experience (`/` & `/routes`)**: Show smooth live bus movement on Mysuru map, click a bus/stop, switch to `/routes` to compare free-flow vs traffic-adjusted ETA.
3. **1:45 – 3:00 | Live Scenario Injection (`/demo`)**: Trigger **Scenario 2 (Heavy Congestion)** and **Scenario 3 (Road Blockage)**, then **Scenario 4 (Recovery)**; point out the Simulation Monitor and GPS Telemetry Table updating from backend WebSockets.
4. **3:00 – 4:15 | Smart Corridor Subsystems (`/control-centre`)**: Trigger **Scenario 9 (Integrated Smart Corridor)** and walk through the **Unified Event Feed**, **ADAS Safety**, **V2I Signal Priority**, and **Dynamic EV Charging** tabs.
5. **4:15 – 5:00 | Operator Control & Mobile Sharing (`/operator` + `apps/mobile`)**: Briefly show `/operator` simulation speed/announcements and explain how riders access the web URL or Expo mobile app via QR code.

---

## 5. How to Run Locally & Share with Users

### Local Development / Conference Laptop Setup
```powershell
# 1. Seed database (if needed)
backend\.venv\Scripts\python.exe scripts\seed_database.py

# 2. Start Backend API + WebSocket + 15s Simulator (port 8000)
backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000

# 3. Start Web App (port 5173)
Set-Location "apps\web"
node ./node_modules/vite/bin/vite.js --port 5173
```

### Sharing with Conference Attendees & Public Users
- **Web App:** Host the FastAPI backend (HTTPS + WSS) and deploy `apps/web/dist` behind Nginx/Cloudflare/Vercel/Render, then share the public URL or a **QR code**.
- **Mobile App (`apps/mobile`):** Run `npx expo start --tunnel` for instant Expo Go QR scanning during demos, or build an installable Android `.apk`/`.aab` and iOS `.ipa` via **EAS Build** (`eas build --platform android --profile preview`).
