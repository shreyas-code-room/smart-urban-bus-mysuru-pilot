$ErrorActionPreference = "Stop"

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example"
}

if (-not (Test-Path "backend\.venv")) {
    python -m venv backend\.venv
}

backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

Push-Location backend
..\backend\.venv\Scripts\alembic.exe upgrade head
Pop-Location

backend\.venv\Scripts\python.exe scripts\seed_database.py
backend\.venv\Scripts\python.exe services\eta-engine\train_ml.py

Push-Location apps\web
npm install
npm run build
Pop-Location

Write-Host "Setup complete! Start backend with:"
Write-Host '$env:PYTHONPATH="$PWD\backend"; backend\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000'
