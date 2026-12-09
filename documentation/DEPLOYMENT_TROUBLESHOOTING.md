# Deployment Troubleshooting

1. **`psycopg2` ModuleNotFoundError:** Ensure `DATABASE_URL` is normalized (`postgresql+psycopg://`), handled automatically by `backend/app/database/session.py` and `backend/migrations/env.py`.
2. **`type "geometry" does not exist` during Alembic:** Run `CREATE EXTENSION IF NOT EXISTS postgis;` on the PostgreSQL database before `alembic upgrade head`.
3. **Cold start delay (30–60s):** Expected on Render Free Web Service after 15 minutes of inactivity; wait for the container to wake and refresh.
4. **WebSocket fails to connect:** Verify `wss://` is used on `https://` pages (`apps/web/src/services/api.ts` derives `wss://` automatically from `window.location.origin`).
5. **Duplicate GPS updates:** Confirm `--workers 1` in `Dockerfile.production` and no external simulator is running.
