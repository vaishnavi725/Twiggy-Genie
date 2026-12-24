# Local development launcher using a fast local SQLite database.
# Keeps Supabase strictly for production (Fly.io secrets).
$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot
$env:DATABASE_URL = "sqlite:///./twiggy_genie.db"
$env:APP_ENV = "development"
$env:ENABLE_ORDER_SIMULATOR = "true"

Write-Host "Ensuring local SQLite schema and idempotent seed..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" -c "from app.db.base import Base; from app.db.session import engine; import app.models; Base.metadata.create_all(bind=engine)"
& ".\.venv\Scripts\python.exe" -m app.db.seed
& ".\.venv\Scripts\python.exe" -m app.db.seed_demo_users

Write-Host "Starting Twiggy Genie API at http://127.0.0.1:8000 (local SQLite)..." -ForegroundColor Green
& ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
