# Production Security Checklist

- [ ] `APP_ENV=production` set in Render Environment.
- [ ] `JWT_SECRET` generated securely (not the dev fallback string).
- [ ] Predictable passwords (`Admin@123`, `Operator@123`, `Passenger@123`) are **not** provisioned in production.
- [ ] `DATABASE_URL` uses Render Internal Database URL (never hardcoded in `render.yaml` or `Dockerfile.production`).
- [ ] `.env`, `*.db`, `*.zip`, and `.git` excluded via `.dockerignore` and `.gitignore`.
- [ ] `--workers 1` enforced so only one integrated simulator runs.
- [ ] HTTPS (`https://*.onrender.com`) and WSS (`wss://*.onrender.com/ws/live`) verified.
- [ ] No secrets or credentials exposed in logs or screen-shared URLs.
