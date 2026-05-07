$ErrorActionPreference = 'Continue'

# Resolve paths relative to this script
$scriptRoot = $PSScriptRoot
$repoRoot   = Resolve-Path (Join-Path $scriptRoot '..')

Write-Host '=== Quick Start: Retrieval Agent System ===' -ForegroundColor Cyan
Write-Host ''

# ---------------------------------------------------------------------------
# Preflight checks
# ---------------------------------------------------------------------------

$preflightOk = $true

# Docker
$dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
if (-not $dockerCmd) {
    Write-Host '[FAIL] docker is not on PATH' -ForegroundColor Red
    $preflightOk = $false
} else {
    try {
        $null = docker info 2>$null
        Write-Host '[OK]   Docker is running' -ForegroundColor Green
    } catch {
        Write-Host '[FAIL] Docker daemon is not running' -ForegroundColor Red
        $preflightOk = $false
    }
}

# Backend virtual environment
$venvPython = Join-Path $repoRoot 'Backend\.venv\Scripts\python.exe'
if (Test-Path $venvPython) {
    Write-Host '[OK]   Backend venv found' -ForegroundColor Green
} else {
    Write-Host '[FAIL] Backend venv missing. Run: scripts\setup-backend-env.ps1' -ForegroundColor Red
    $preflightOk = $false
}

# Frontend node_modules
$nodeModules = Join-Path $repoRoot 'my-app\node_modules'
if (Test-Path $nodeModules) {
    Write-Host '[OK]   Frontend dependencies installed' -ForegroundColor Green
} else {
    Write-Host '[FAIL] Frontend node_modules not found. Run: cd my-app && npm install' -ForegroundColor Red
    $preflightOk = $false
}

if (-not $preflightOk) {
    Write-Host ''
    Write-Host 'Preflight failed. Please fix the issues above.' -ForegroundColor Red
    exit 1
}

Write-Host ''

# ---------------------------------------------------------------------------
# Helper: wait for HTTP endpoint
# ---------------------------------------------------------------------------

function Wait-ForService {
    param([string]$Url, [string]$Name, [int]$Timeout = 30)
    $deadline = (Get-Date).AddSeconds($Timeout)
    Write-Host "Waiting for $Name..." -ForegroundColor Gray -NoNewline
    while ((Get-Date) -lt $deadline) {
        try {
            $null = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
            Write-Host " ready" -ForegroundColor Green
            return $true
        } catch { }
        Start-Sleep -Seconds 2
    }
    Write-Host " timeout" -ForegroundColor Red
    return $false
}

# ---------------------------------------------------------------------------
# Start services in background jobs
# ---------------------------------------------------------------------------

Write-Host 'Starting services...' -ForegroundColor Yellow

# 1. Qdrant via docker compose
Write-Host '  [1/3] Qdrant (Docker)...' -ForegroundColor White -NoNewline
docker compose up -d qdrant 2>$null
if (Wait-ForService -Url 'http://localhost:6333/healthz' -Name 'Qdrant') {
    Write-Host '  [OK] Qdrant' -ForegroundColor Green
} else {
    Write-Host '  [WARN] Qdrant may not be ready' -ForegroundColor Yellow
}

# 2. Backend FastAPI
Write-Host '  [2/3] Backend (FastAPI)...' -ForegroundColor White -NoNewline
$backendJob = Start-Job -ScriptBlock {
    param($python, $backendDir)
    Set-Location $backendDir
    & $python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
} -ArgumentList $venvPython, (Join-Path $repoRoot 'Backend')
Write-Host " started (Job ID: $($backendJob.Id))" -ForegroundColor Green

# Wait for backend
Start-Sleep -Seconds 3
if (Wait-ForService -Url 'http://localhost:8000/health' -Name 'Backend') {
    Write-Host '  [OK] Backend' -ForegroundColor Green
} else {
    Write-Host '  [WARN] Backend may not be ready yet' -ForegroundColor Yellow
}

# 3. Frontend Next.js
Write-Host '  [3/3] Frontend (Next.js)...' -ForegroundColor White -NoNewline
$frontendJob = Start-Job -ScriptBlock {
    param($repoRoot)
    Set-Location (Join-Path $repoRoot 'my-app')
    npm run dev
} -ArgumentList $repoRoot
Write-Host " started (Job ID: $($frontendJob.Id))" -ForegroundColor Green

# Brief wait for frontend
Start-Sleep -Seconds 5

# ---------------------------------------------------------------------------
# Final status
# ---------------------------------------------------------------------------

Write-Host ''
Write-Host '=== All Services Started ===' -ForegroundColor Cyan
Write-Host ''
Write-Host 'Service URLs:' -ForegroundColor Green
Write-Host '  Frontend:  http://localhost:3000' -ForegroundColor White
Write-Host '  Backend:   http://localhost:8000' -ForegroundColor White
Write-Host '  Qdrant:    http://localhost:6333' -ForegroundColor White
Write-Host ''
Write-Host 'Background Job IDs:' -ForegroundColor Yellow
Write-Host "  Backend:  $($backendJob.Id)" -ForegroundColor White
Write-Host "  Frontend: $($frontendJob.Id)" -ForegroundColor White
Write-Host ''
Write-Host 'To stop services:' -ForegroundColor Yellow
Write-Host '  Stop-Job -Id <job_id>  (to stop a service)' -ForegroundColor Gray
Write-Host '  docker compose stop     (to stop Qdrant)' -ForegroundColor Gray
Write-Host '  Get-Job | Stop-Job      (to stop all background jobs)' -ForegroundColor Gray
Write-Host ''
Write-Host 'To verify:' -ForegroundColor Yellow
Write-Host '  .\scripts\smoke-test.ps1' -ForegroundColor Gray
