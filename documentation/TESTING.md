# Testing & QA Documentation

## 1. Backend Automated Tests (`backend/tests/test_platform.py`)
Executed via Pytest (`backend\.venv\Scripts\pytest.exe backend\tests\test_platform.py -v`):
- `test_auth_and_rbac`: Passenger registration, JWT issuance, role-based authorization (`403 Forbidden` on admin endpoints for passenger tokens), and `/api/auth/me`.
- `test_routes_stops_and_nearby`: Route listing and geospatial `/api/stops/nearby` lookup.
- `test_gps_validation_and_ingestion`: Mysuru coordinate boundary validation (`422` for out-of-range coordinates), telemetry ingestion, and duplicate-timestamp idempotency.
- `test_end_to_end_traffic_delay_notification_dedup_and_recovery`:
  1. Subscribes a passenger + registers an Android FCM token.
  2. Triggers `HEAVY` congestion on `MY-R02-SEG-1`.
  3. Verifies only intersecting bus (`MY-102`) is impacted while non-intersecting bus (`MY-101`) is unaffected.
  4. Verifies ETA increases above the 300s threshold and dispatches 1 `TRAFFIC_DELAY` notification.
  5. Sends subsequent congested GPS telemetry and asserts cooldown deduplication prevents duplicate alerts.
  6. Resolves traffic event and verifies ETA normalizes and `TRAFFIC_RECOVERY` notification is dispatched.
- `test_websocket_live_and_stale_scenario`: Verifies `/ws/live` emits `bus.location.updated` envelopes and Scenario 5 marks disconnected buses `STALE`.

## 2. Web Frontend Automated Tests (`apps/web/src/test/App.test.tsx`)
Executed via Vitest (`cd apps/web && npm test`) + production TypeScript/Vite build (`npm run build`).

## 3. Mobile Application Verification (`apps/mobile`)
TypeScript strict validation (`cd apps/mobile && npm run typecheck`) and Expo dev build verification.
