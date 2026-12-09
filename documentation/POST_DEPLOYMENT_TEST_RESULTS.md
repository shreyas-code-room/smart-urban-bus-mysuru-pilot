# Post-Deployment Test Results (Render)

> Fill in actual observed results after deploying to `https://<your-app>.onrender.com`.

| Check | Target | Status | Notes |
|---|---|---|---|
| Health Check | `GET /health` | PENDING | Expect `200 OK`, `simulation_status: RUNNING` |
| React SPA Homepage | `GET /` & `/control-centre` | PENDING | Verify map tiles, buses, and assets load |
| Secure WebSocket | `wss://<app>/ws/live` | PENDING | Verify live updates & reconnect |
| PostgreSQL + PostGIS | `SELECT PostGIS_Version();` | PENDING | Confirm migrations & seeded routes/buses |
| Auth & RBAC | `POST /api/auth/login` | PENDING | Verify provisioned admin login |
| Scenarios 1–9 | `/demo` & `/control-centre` | PENDING | Verify single simulator & event feed |
