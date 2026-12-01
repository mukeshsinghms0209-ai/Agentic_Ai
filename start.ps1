$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Building DeadlinePilot AI production frontend..." -ForegroundColor Cyan
Push-Location "$Root\frontend"
if (-not (Test-Path "node_modules")) {
    cmd /c npm install
}
cmd /c npm run build
Pop-Location

Write-Host "Starting DeadlinePilot AI Unified Web App at http://127.0.0.1:8000 ..." -ForegroundColor Green
Push-Location "$Root\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Pop-Location
