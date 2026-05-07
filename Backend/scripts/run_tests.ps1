Param()

$ErrorActionPreference = "Stop"

if (-not (Test-Path ".\.venv\Scripts\Activate.ps1")) {
    Write-Error "Virtual environment not found. Run scripts/setup_venv.ps1 first."
}

. .\.venv\Scripts\Activate.ps1
pytest
