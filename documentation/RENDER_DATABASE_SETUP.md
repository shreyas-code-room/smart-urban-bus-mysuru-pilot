# Render PostgreSQL & PostGIS Setup

## 1. Driver Normalization
Render PostgreSQL provides `postgres://...` or `postgresql://...` connection strings. `backend/app/database/session.py` and `backend/migrations/env.py` automatically normalize these to `postgresql+psycopg://...` for `psycopg` v3, with compact free-tier pooling (`pool_size=3, max_overflow=2, pool_recycle=300`).

## 2. PostGIS Initialization (Required Before Migrations)
Models in `backend/app/models/domain.py` and `56219d63bd77_initial_schema.py` use `geoalchemy2.types.Geometry(..., srid=4326)` on PostgreSQL. Enable PostGIS first:

```sql
CREATE EXTENSION IF NOT EXISTS postgis;
SELECT PostGIS_Version();
```

## 3. Schema Migration (Run Once per Release, Not per Worker)
From the Render Web Service Shell (or one-off job):

```bash
alembic -c /app/backend/alembic.ini upgrade head
```

## 4. First-Time Safe Seeding (No Predictable Default Passwords)
In `APP_ENV=production`, `scripts/seed_database.py` rejects hardcoded dev passwords (`Admin@123`, `Operator@123`, `Passenger@123`). Provide strong passwords via environment variables during the initial seed only:

```bash
SEED_ADMIN_PASSWORD="<strong-admin-password>" \
SEED_OPERATOR_PASSWORD="<strong-operator-password>" \
python /app/scripts/seed_database.py
```

`seed_database.py` is idempotent and preserves existing records.

## 5. Free Database Expiration Notice
Render Free PostgreSQL databases expire after **30 days** and have limited connections/storage. Export backups regularly (`pg_dump`) and upgrade to a paid plan before long-term production use.
