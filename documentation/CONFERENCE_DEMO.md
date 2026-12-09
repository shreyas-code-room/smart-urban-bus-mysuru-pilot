# Conference Demonstration Guide

## Overview
The **Conference Demonstration** page (`/demo`) runs an automated **15-second GPS simulation** (`GPS_UPDATE_INTERVAL=15`, `GPS_STALE_THRESHOLD_SECONDS=45`) across Mysuru's 3 curated OSRM demonstration corridors (`MY-R01`, `MY-R02`, `MY-R03`) and 5 virtual buses (`MY-101`–`MY-105`), with all data explicitly marked as `SIMULATED_GPS` / `[DEMO SIMULATION]`.

## Pre-Demo Checklist
1. Verify `.env` has `GPS_UPDATE_INTERVAL=15`, `GPS_STALE_THRESHOLD_SECONDS=45`, `ETA_DELAY_THRESHOLD=300`, `NOTIFICATION_COOLDOWN=600`, `TRAFFIC_PROVIDER=simulation`.
2. Launch the platform using `start_platform.bat` (or start FastAPI on `:8000` and Vite on `:5173`).
3. Open `http://localhost:5173/demo` and click **Unlock Demo Controls (Admin)** (or sign in at `/login` with `admin@mysurusmartbus.in` / `Admin@123`).
4. Optionally open the Expo mobile app (`apps/mobile`) signed in as `passenger@mysurusmartbus.in`.

## Live Conference Walkthrough (`/demo`)
1. **Simulation Monitor & Telemetry Table:** Show the top **Simulation Monitor** displaying `RUNNING`, `15s` interval, last/next update timestamps, active buses (`5 / 5`), WebSocket status, `SIMULATION` traffic feed, and `SIMULATED_GPS (Demo Only)` label. Every 15 seconds, the **Recent GPS Telemetry Activity** table appends real backend-processed coordinates.
2. **Scenario 1 — Normal Bus Movement:** Buses `MY-101`–`MY-105` advance smoothly along `MY-R01`–`MY-R03` with `NORMAL` traffic and baseline ETAs.
3. **Scenario 2 — Traffic Congestion:** Click *2. Heavy Congestion*. `MY-102` slows on `MY-R02-SEG-1`, ETA jumps above the 5-minute threshold, and an event-driven `[DEMO SIMULATION]` delay notification is created (never spammed every 15s due to the 600s cooldown).
4. **Scenario 3 — Road Blockage:** Click *3. Road Blockage*. The corridor segment is marked `BLOCKED`, `MY-102` halts instead of crossing the closure, and a diversion alert is dispatched.
5. **Scenario 4 — Traffic Recovery:** Click *4. Traffic Recovery*. Incidents resolve, normal speed resumes, ETA improves, and a recovery notification is dispatched.
6. **Scenario 5 — GPS Disconnection:** Click *5. GPS Disconnection*. Telemetry stops exclusively for `MY-102`, and freshness detection marks it `STALE` after 45 seconds without updates.
