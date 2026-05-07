$ErrorActionPreference = 'Stop'

$python = Join-Path $PSScriptRoot '..\Backend\.venv\Scripts\python.exe'
$resolved = Resolve-Path $python -ErrorAction SilentlyContinue

if (-not $resolved) {
    throw 'Backend virtual environment is missing. Run scripts/setup-backend-env.ps1 first.'
}

& $resolved.Path -m pytest -v
