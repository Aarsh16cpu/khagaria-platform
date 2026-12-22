$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Resetting demo database and uploads..." -ForegroundColor Cyan
& (Join-Path $RepoRoot "reset_demo.ps1")
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"

Write-Host "Starting backend (port 8000) and frontend (port 5173) in separate windows..." -ForegroundColor Cyan

Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$BackendDir'; .\.venv\Scripts\Activate.ps1; uvicorn app.main:app --host 127.0.0.1 --port 8000"
)

Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$FrontendDir'; `$env:PATH = 'C:\Program Files\nodejs;' + `$env:PATH; npm run dev -- --host 127.0.0.1 --port 5173"
)

Write-Host ""
Write-Host "Demo URLs:" -ForegroundColor Green
Write-Host "  Officer Dashboard : http://127.0.0.1:5173/officer"
Write-Host "  Field Tasks       : http://127.0.0.1:5173/field"
Write-Host "  Review Hub        : http://127.0.0.1:5173/officer/review"
Write-Host "  Public Portal     : http://127.0.0.1:5173/public"
Write-Host "  Backend Health    : http://127.0.0.1:8000/health"
