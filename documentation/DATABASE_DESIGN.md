# Database Design & Migrations

## Engine Support
- **Production / Docker:** PostgreSQL 16 + PostGIS 3.4 (`SRID=4326` geometry columns via `GeoAlchemy2`).
- **Local Development / CI Fallback:** SQLite with GeoJSON/WKT text columns and identical relational constraints.
- **Migrations:** Managed strictly with Alembic (`backend/migrations/`).

## Tables Implemented (`backend/app/models/domain.py`)
1. `users` — Passenger, operator, and admin accounts with `bcrypt` password hashes.
2. `routes` — Corridor definitions, GeoJSON + PostGIS `LineString`, distance, baseline duration, and provenance.
3. `bus_stops` — Stop codes, names, coordinates, PostGIS `Point`, landmark, and OSM verification status.
4. `route_stops` — Ordered stop sequence per route with `dwell_time_seconds` and `distance_from_start_m`.
5. `buses` — Fleet registry (`MY-101`..`MY-105`), assigned route, operational status, and `data_mode`.
6. `bus_assignments` — Assignment history (`assigned_at`, `unassigned_at`).
7. `gps_locations` — Historical telemetry log indexed by `(bus_id, recorded_at)`.
8. `live_bus_status` — Hot operational state per bus so live map queries do not scan GPS history.
9. `road_segments` — Mysuru OSM & corridor road segments for traffic targeting.
10. `traffic_events` — Active and historical traffic events (`MODERATE`, `HEAVY`, `BLOCKED`, `RECOVERY`).
11. `eta_predictions` — Stored baseline vs traffic-adjusted arrival predictions.
12. `notifications` — Dispatched delay, approaching, diversion, recovery, and announcement alerts.
13. `user_subscriptions` — Passenger route/stop/bus notification subscriptions & preferences.
14. `device_tokens` — Registered Android/iOS/Web FCM push tokens.
15. `simulation_scenarios` — Saved conference demonstration scenarios.
16. `audit_logs` — Security and operator action audit trail.

## Backup & Restore (PostgreSQL)
```bash
# Backup
pg_dump -U smartbus -F c -f smart_urban_bus_backup.dump smart_urban_bus

# Restore
pg_restore -U smartbus -d smart_urban_bus -c smart_urban_bus_backup.dump
```
