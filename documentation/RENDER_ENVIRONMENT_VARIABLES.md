# Render Environment Variables

Configure these variables in the Render Dashboard (**Environment** tab) — never commit `.env` or secrets to GitHub.

| Variable | Required | Production Value / Source | Notes |
|---|---|---|---|
| `APP_ENV` | Yes | `production` | Disables dev default seed passwords |
| `APP_NAME` | Yes | `Smart Urban Bus – Mysuru Pilot API` | FastAPI title |
| `DATABASE_URL` | Yes | Render `fromDatabase` Internal URL | Auto-normalized to `postgresql+psycopg://` |
| `JWT_SECRET` | Yes | Render `generateValue: true` (32+ bytes) | Never use dev fallback in production |
| `JWT_ALGORITHM` | Yes | `HS256` | JWT signing algorithm |
| `CORS_ORIGINS` | Recommended | `https://<your-app>.onrender.com` | Same-origin SPA; add mobile/extra origins if needed |
| `GPS_UPDATE_INTERVAL` | Yes | `15` | 15-second conference telemetry interval |
| `SIMULATION_SPEED` | Yes | `1.0` | Simulator speed multiplier |
| `ETA_DELAY_THRESHOLD` | Yes | `300` | Delay alert threshold (seconds) |
| `NOTIFICATION_COOLDOWN` | Yes | `600` | Duplicate alert suppression window (seconds) |
| `GPS_STALE_THRESHOLD_SECONDS` | Yes | `45` | Marks bus `STALE` after 45s without telemetry |
| `TRAFFIC_PROVIDER` | Yes | `simulation` | Uses built-in traffic simulation |
| `TOMTOM_API_KEY` | Optional | *(leave blank for demo)* | External traffic API if enabled |
| `HERE_API_KEY` | Optional | *(leave blank for demo)* | External traffic API if enabled |
| `SEED_ADMIN_PASSWORD` | First seed only | *(set via Shell during initial seed)* | Remove after first seed |
