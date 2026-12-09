# Website Maintenance Guide

## Updating the Website
1. Make changes locally and run `apps/web` build + `vitest` and backend `pytest`.
2. Commit and push to your Render-connected GitHub branch (`deployment/render-hosting` or `main`).
3. Render automatically triggers a new Docker build and zero-downtime swap on push.

## Logs, Restarts & Suspend/Resume
- **View Logs:** Render Dashboard -> `smart-urban-bus-mysuru` -> **Logs**.
- **Restart / Suspend:** Use **Manual Deploy** / **Restart Service** or **Suspend Service** in Render Dashboard when taking the demo offline.

## Database Migrations & Backups
- Run `alembic -c /app/backend/alembic.ini upgrade head` from Render Shell whenever new migrations are added.
- Back up PostgreSQL before upgrades using `pg_dump "$EXTERNAL_DATABASE_URL" > backup.sql`.
- **Render Free Limit:** Free PostgreSQL expires after **30 days**. Upgrade to Starter PostgreSQL + Starter Web Service before long-term production use to eliminate 15-minute sleep and 30-day DB expiry.
