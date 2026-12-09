# API Documentation – Smart Urban Bus (Mysuru Pilot)

Interactive OpenAPI (Swagger) documentation is served automatically at `/docs` and ReDoc at `/redoc`.

## Authentication
- `POST /api/auth/register` — Register a new `passenger` account; returns access & refresh JWTs.
- `POST /api/auth/login` — Authenticate with email/password; returns access & refresh JWTs.
- `POST /api/auth/refresh` — Exchange refresh token for a fresh access token.
- `GET /api/auth/me` — Return the authenticated user profile.

## Buses & GPS Telemetry
- `GET /api/buses` — List buses with live location, speed, ETA, traffic status, and `is_stale` check. Supports `route_code`, `search`, `status`.
- `GET /api/buses/{bus_id}` — Fetch bus detail by UUID or `bus_code` (e.g., `MY-102`).
- `POST /api/telemetry/gps` — Ingest GPS telemetry (`bus_id`, `latitude` ∈ [12.0, 12.6], `longitude` ∈ [76.3, 77.0], `speed_kmh`, `heading`, `timestamp`, `source_type`, `simulation_flag`). Deduplicates identical timestamps, updates `live_bus_status`, recalculates ETA, evaluates delay alerts, and broadcasts WebSocket events.
- `GET /api/buses/{bus_id}/location` — Latest known bus position.
- `GET /api/buses/{bus_id}/history` — Historical GPS points.
- `POST /api/admin/buses` *(Admin/Operator)* — Register a new bus.
- `PUT /api/admin/buses/{bus_id}` *(Admin/Operator)* — Edit or reassign bus route.

## Routes & Stops
- `GET /api/routes` — List configured routes with GeoJSON geometry, ordered stops, and assigned buses.
- `GET /api/routes/{route_id}` — Get route by UUID or `route_code`.
- `POST /api/admin/routes` *(Admin/Operator)* — Create route.
- `PUT /api/admin/routes/{route_id}` *(Admin/Operator)* — Update route & stop sequence.
- `GET /api/stops` — Search active Mysuru stops.
- `GET /api/stops/nearby?lat=&lon=&radius_m=` — Find stops near coordinates.
- `GET /api/stops/{stop_id}` — Stop details and approaching buses with predicted ETAs.
- `POST /api/admin/stops` *(Admin/Operator)* — Create stop.

## Traffic, ETA, Simulation & Notifications
- `GET /api/traffic/segments` — List Mysuru road segments.
- `GET /api/traffic/events` — List traffic incidents (`active_only=true|false`).
- `GET /api/traffic/provider-status` — Inspect active provider (`tomtom`, `here`, or `simulation_fallback`).
- `POST /api/admin/traffic-events` *(Admin/Operator)* — Create congestion or blockage event.
- `PUT /api/admin/traffic-events/{event_id}` *(Admin/Operator)* — Update traffic event.
- `POST /api/admin/traffic-events/{event_id}/resolve` *(Admin/Operator)* — Resolve event & dispatch recovery ETA/alerts.
- `GET /api/buses/{bus_id}/eta` — Per-stop baseline vs traffic-adjusted ETA.
- `GET /api/routes/{route_id}/etas` — ETAs for all buses on a route.
- `GET /api/analytics/predictions` — Prediction breakdown and offline ML MAE/MedAE/RMSE benchmarks.
- `GET /api/simulations/status` — Current simulation status (`RUNNING`/`PAUSED`, speed multiplier).
- `POST /api/admin/simulations/start|pause|resume|reset` *(Admin/Operator)* — Simulation lifecycle controls.
- `POST /api/admin/simulations/scenario` *(Admin/Operator)* — Trigger Conference Demo Scenario 1–5.
- `GET /api/notifications` — List notifications.
- `GET/POST/DELETE /api/notifications/subscriptions` — Passenger route/stop/bus alert subscriptions.
- `POST /api/notifications/device-token` — Register Android/iOS FCM token.
- `POST /api/notifications/announcements` *(Admin/Operator)* — Broadcast service announcement.

## Real-Time WebSocket (`/ws/live`)
Broadcasts JSON envelopes containing `event_id`, `event_type`, `timestamp`, `entity`, `payload`, and `source`:
- `bus.location.updated`, `bus.status.changed`, `bus.eta.updated`, `bus.delay.detected`
- `traffic.event.created`, `traffic.event.updated`, `traffic.event.resolved`
- `notification.created`, `simulation.started`, `simulation.paused`, `simulation.completed`
