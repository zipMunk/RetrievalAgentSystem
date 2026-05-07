$ErrorActionPreference = 'Stop'

$backendRoot = Join-Path $PSScriptRoot '..\Backend'
$python = Join-Path $backendRoot '.venv\Scripts\python.exe'
$envFile = Join-Path $backendRoot '.env'
$appPort = 8000

if (Test-Path $envFile) {
    $portLine = Get-Content -LiteralPath $envFile | Where-Object { $_ -match '^APP_PORT=' } | Select-Object -First 1
    if ($portLine -and $portLine -match '^APP_PORT=(\d+)$') {
        $appPort = [int]$Matches[1]
    }
}

$resolved = Resolve-Path $python -ErrorAction SilentlyContinue

if (-not $resolved) {
    throw 'Backend virtual environment is missing. Run scripts/setup-backend-env.ps1 first.'
}

Push-Location $backendRoot
try {
    & $resolved.Path -m uvicorn app.main:app --host 0.0.0.0 --port $appPort --reload
}
finally {
    Pop-Location
}
