# Deployment & External Integrations Guide

## Environment Configuration (`.env`)
Copy `.env.example` to `.env`. Never commit `.env` or Firebase service-account JSON files.

| Variable | Default / Purpose |
|---|---|
| `DATABASE_URL` | `sqlite:///./data/smart_urban_bus.db` locally; `postgresql+psycopg://...` in Docker/Prod |
| `JWT_SECRET` | Long random secret in production |
| `TOMTOM_API_KEY` / `HERE_API_KEY` | Optional external traffic keys; leave empty for simulation fallback |
| `FIREBASE_PROJECT_ID` / `FIREBASE_CREDENTIALS_PATH` | Optional path to FCM service account JSON; leave empty for local delivery logging |
| `ETA_DELAY_THRESHOLD` | Seconds of delay before alerting passengers (default `300`) |
| `NOTIFICATION_COOLDOWN` | Deduplication window in seconds (default `600`) |

## Production Docker Deployment
1. Provision a VM or managed container service with HTTPS (e.g. Caddy/Nginx TLS termination).
2. Configure `.env` with PostgreSQL/PostGIS credentials and a strong `JWT_SECRET`.
3. Run `docker compose up --build -d`.
4. Build Android APK/AAB via Expo EAS (`cd apps/mobile && eas build --platform android`).
