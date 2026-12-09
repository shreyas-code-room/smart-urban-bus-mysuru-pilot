#!/usr/bin/env bash
set -euo pipefail

if [ ! -f .env ]; then
  cp .env.example .env
fi

python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt

(cd backend && ../backend/.venv/bin/alembic upgrade head)
backend/.venv/bin/python scripts/seed_database.py
backend/.venv/bin/python services/eta-engine/train_ml.py

(cd apps/web && npm install && npm run build)
echo "Setup complete."
