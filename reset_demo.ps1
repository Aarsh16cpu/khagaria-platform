$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location (Join-Path $RepoRoot "backend")

$VenvActivate = Join-Path $RepoRoot "backend\.venv\Scripts\Activate.ps1"
if (-not (Test-Path $VenvActivate)) {
    Write-Error "Backend virtual environment not found at $VenvActivate"
    exit 1
}

. $VenvActivate
python -m alembic upgrade head
python seeds\reset_demo.py --yes
