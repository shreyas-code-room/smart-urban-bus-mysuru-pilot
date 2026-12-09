# Render Deployment Guide — Smart Urban Bus (Mysuru Pilot)

## Architecture
- **1 × Render Free Web Service** (`smart-urban-bus-mysuru`, Docker runtime using `infrastructure/docker/Dockerfile.production`)
- **1 × Render Free PostgreSQL** (`smartbus-mysuru-db`, same region)
- Same-origin React SPA (`/app/apps/web/dist`) + FastAPI REST API + `/ws/live` WebSocket + 1 integrated `sim_manager` loop (`--workers 1`).

## Step-by-Step Render Dashboard Deployment

1. Open <https://dashboard.render.com/>.
2. **Option A (Blueprint):** Click **New + -> Blueprint**, connect your GitHub repository, select branch `deployment/render-hosting` (or `main`), and review `render.yaml` (`smartbus-mysuru-db` + `smart-urban-bus-mysuru`).
   **Option B (Manual Dashboard):**
   - Click **New + -> PostgreSQL**, name `smartbus-mysuru-db`, Database `smart_urban_bus`, User `smartbus_admin`, Plan **Free**, Region **Singapore** (or nearest).
   - Click **New + -> Web Service**, connect your GitHub repo, select **Docker**, Dockerfile Path `infrastructure/docker/Dockerfile.production`, Docker Context `.`, Plan **Free**, Health Check Path `/health`.
3. Configure **Environment Variables** per [RENDER_ENVIRONMENT_VARIABLES.md](file:///e:/Job%20%26%20Internship/SMART%20URBAN%20BUS%20%E2%80%93%20MYSURU%20PILOT/documentation/RENDER_ENVIRONMENT_VARIABLES.md) (use the **Internal Database URL** for `DATABASE_URL`).
4. **Initialize PostGIS & Run Migrations (First-Time Setup):**
   Open Render Shell (or connect via `psql` using External URL once) and follow [RENDER_DATABASE_SETUP.md](file:///e:/Job%20%26%20Internship/SMART%20URBAN%20BUS%20%E2%80%93%20MYSURU%20PILOT/documentation/RENDER_DATABASE_SETUP.md):
   - Enable PostGIS (`CREATE EXTENSION IF NOT EXISTS postgis;`).
   - Run `alembic -c /app/backend/alembic.ini upgrade head`.
   - Set `SEED_ADMIN_PASSWORD` temporarily in Shell and run `python /app/scripts/seed_database.py`.
5. Inspect Render build and runtime logs (`uvicorn` listening on `$PORT`, `/health` returning `200`).
6. Verify the public `https://<service>.onrender.com` URL and record results in `POST_DEPLOYMENT_TEST_RESULTS.md`.
