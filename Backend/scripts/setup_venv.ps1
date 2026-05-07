Param()

$ErrorActionPreference = "Stop"

Write-Host "[1/4] Checking Python..."
python --version

Write-Host "[2/4] Creating virtual environment (.venv)..."
python -m venv .venv

Write-Host "[3/4] Activating virtual environment..."
. .\.venv\Scripts\Activate.ps1

Write-Host "[4/4] Installing dependencies..."
python -m pip install --upgrade pip
pip install -r requirements.txt

Write-Host "Done. Activate later with: .\.venv\Scripts\Activate.ps1"
