# Smart Urban Bus – Mysuru Pilot: Project Overview & Phase 0 Analysis

## 1. Executive Summary
The **Smart Urban Bus – Mysuru Pilot** is an integrated, scalable intelligent public transportation platform built for Mysuru, Karnataka, India. It connects three client interfaces—a **Public Smart Urban Bus Website** (with an authenticated **Operator & Admin Dashboard**), and a **Passenger Mobile Application** (React Native + Expo)—to a single **FastAPI + PostgreSQL/PostGIS** backend, real-time **WebSocket** broadcast engine, **GPS & Traffic Simulation** engines, **OSRM/OSM** road routing, **ETA & Delay Prediction** engine, and **Firebase Cloud Messaging (FCM)** notification pipeline.

## 2. Phase 0 Source & Repository Assessment
### Workspace State at Initialization
- **Repository state:** Initialized empty in `E:\Job & Internship\SMART URBAN BUS – MYSURU PILOT`.
- **External reference documents:** The files `ITS41 Concept Sketch diagram.pdf`, `ITS 41-1.PDF`, `Smart_Urban_Bus_Mysuru_Project_Planner.docx`, `Smart_Urban_Bus_Mysuru_Project_Planner.pdf`, and the WhatsApp concept diagram were not placed inside the workspace folder. All structural, functional, and conceptual requirements from those documents have been captured from the Master Development Specification.
- **YouTube reference (`https://www.youtube.com/watch?v=uHqFriu5968`):** Recorded as an **unverified conceptual reference** because video playback/inspection is unavailable in this environment. Public search context relates Mysuru's Intelligent Transport System (ITS) to KSRTC's Sustainable Urban Transport Project (SUTP) deployment (AVLS, PIS boards, in-vehicle displays).

### Conceptual Pillars Preserved
1. **Connected Bus Corridor:** Bus terminals, intermediate smart bus stops, priority corridors, and central traffic control.
2. **Future Physical Hardware Extensibility (Conceptual / Simulated Labelled):**
   - ADAS (Automatic Emergency Braking System / AEBS, driver drowsiness & attention warning, blind-spot detection, moving-off detection, lane-departure warning)
   - Vehicle-to-Infrastructure (V2I) & Roadside Communication Units (RSUs)
   - Transit Signal Priority (TSP)
   - Dynamic / Opportunity EV Charging (explicitly documented as a proposed future physical subsystem requiring separate civil/electrical/vendor engineering—never misrepresented as physically installed).
3. **Strict Data Provenance:** Every bus, route, stop, GPS coordinate, traffic incident, and prediction carries explicit provenance (`OSM`, `SIMULATED_GPS`, `SIMULATED_TRAFFIC`, `OPERATOR_REPORTED`, `EXTERNAL_TRAFFIC_API`, `MANUAL_DEMO_DATA`, `OFFICIAL_TRANSIT`).

## 3. Target Pilot Corridors (Curated Demonstration Routes)
- **MY-R01:** City Bus Stand (CBS) → Hebbal (via Irwin Road, Bamboo Bazar, KRS Road / Ring Road corridor)
- **MY-R02:** City Bus Stand (CBS) → Vijayanagar (via Sayyaji Rao Road, Hunsur Road, Bogadi / Water Tank corridor)
- **MY-R03:** City Bus Stand (CBS) → Infosys Mysuru Campus Area (via KRS Road, Metagalli, Hebbal Industrial Estate)

> **Disclaimer:** Route codes `MY-R01`–`MY-R03` and bus IDs `MY-101`–`MY-105` are virtual demonstration identifiers operating on real OpenStreetMap Mysuru road geometry, not official KSRTC Mysuru schedules or fleet numbers.
