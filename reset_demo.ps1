$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RepoRoot "backend"
$VenvActivate = Join-Path $BackendDir ".venv\Scripts\Activate.ps1"

if (-not (Test-Path $VenvActivate)) {
    Write-Error "Backend virtual environment not found at $VenvActivate"
    exit 1
}

Push-Location $BackendDir
try {
    . $VenvActivate
    python -m alembic upgrade head
    python seeds\reset_demo.py --yes
} finally {
    Pop-Location
}
