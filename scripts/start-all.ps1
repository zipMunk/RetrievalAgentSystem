$ErrorActionPreference = 'Stop'

# Resolve paths relative to this script, not the working directory.
$scriptRoot = $PSScriptRoot
$repoRoot   = Resolve-Path (Join-Path $scriptRoot '..')

Write-Host '=== Starting Retrieval Agent System ===' -ForegroundColor Cyan
Write-Host ''

# ---------------------------------------------------------------------------
# Preflight checks
# ---------------------------------------------------------------------------

$preflightOk = $true

# --- Docker ---
$dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
if (-not $dockerCmd) {
    Write-Host '[FAIL] docker is not on PATH. Install Docker Desktop and restart your terminal.' -ForegroundColor Red
    $preflightOk = $false
} else {
    # Verify Docker daemon is responsive
    try {
        $null = docker info 2>$null
        Write-Host '[OK]   Docker is available and running' -ForegroundColor Green
    } catch {
        Write-Host '[FAIL] Docker is installed but the daemon is not running. Start Docker Desktop.' -ForegroundColor Red
        $preflightOk = $false
    }
}

# --- Backend virtual environment ---
$venvPython = Join-Path $repoRoot 'Backend\.venv\Scripts\python.exe'
if (Test-Path $venvPython) {
    Write-Host '[OK]   Backend virtual environment found' -ForegroundColor Green
} else {
    Write-Host '[FAIL] Backend virtual environment is missing. Run scripts/setup-backend-env.ps1 first.' -ForegroundColor Red
    $preflightOk = $false
}

# --- Frontend node_modules ---
$nodeModules = Join-Path $repoRoot 'my-app\node_modules'
if (Test-Path $nodeModules) {
    Write-Host '[OK]   Frontend dependencies installed' -ForegroundColor Green
} else {
    Write-Host '[FAIL] Frontend node_modules not found. Run "cd my-app && npm install" first.' -ForegroundColor Red
    $preflightOk = $false
}

# --- ngrok (optional) ---
$ngrokExe = Get-Command ngrok -ErrorAction SilentlyContinue
if ($ngrokExe) {
    Write-Host '[OK]   ngrok is installed' -ForegroundColor Green
} else {
    Write-Host '[WARN] ngrok is not installed. Tunnel for cloud Dify will be skipped.' -ForegroundColor Yellow
}

# --- Port availability ---
$ports = @(6333, 8000, 3000)
$portNames = @{ 6333 = 'Qdrant'; 8000 = 'Backend'; 3000 = 'Frontend' }
foreach ($port in $ports) {
    $listener = $null
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $port)
        $listener.Start()
        $listener.Stop()
    } catch {
        $name = $portNames[$port]
        Write-Host "[WARN] Port $port ($name) is already in use. The service may fail to start." -ForegroundColor Yellow
    }
}

if (-not $preflightOk) {
    Write-Host ''
    Write-Host 'Preflight checks failed. Fix the issues above and re-run.' -ForegroundColor Red
    exit 1
}

Write-Host ''
Write-Host 'Preflight checks passed.' -ForegroundColor Green
Write-Host ''

# ---------------------------------------------------------------------------
# Determine terminal launcher (pwsh preferred, powershell.exe as fallback)
# ---------------------------------------------------------------------------

$termCmd = Get-Command pwsh -ErrorAction SilentlyContinue
if ($termCmd) {
    $termExe = 'pwsh'
} else {
    $termCmd = Get-Command powershell -ErrorAction SilentlyContinue
    if ($termCmd) {
        $termExe = 'powershell'
        Write-Host '[INFO] pwsh not found; using Windows PowerShell instead.' -ForegroundColor Yellow
    } else {
        Write-Host '[FAIL] Neither pwsh nor powershell was found on PATH.' -ForegroundColor Red
        exit 1
    }
}

# ---------------------------------------------------------------------------
# Helper: start a service in a new terminal window
# ---------------------------------------------------------------------------

function Start-ServiceWindow {
    param(
        [string]$Name,
        [string]$ScriptPath,
        [string]$Description
    )

    $fullPath = Join-Path $scriptRoot $ScriptPath

    if (-not (Test-Path $fullPath)) {
        Write-Host "[FAIL] Script not found: $fullPath" -ForegroundColor Red
        return $false
    }

    Write-Host "Starting $Name ($Description)..." -ForegroundColor Yellow
    Start-Process $termExe -ArgumentList '-NoExit', '-Command', "& '$fullPath'" -WindowStyle Normal
    Write-Host "  [OK] $Name launched" -ForegroundColor Green
    return $true
}

# ---------------------------------------------------------------------------
# Helper: wait for an HTTP endpoint to respond
# ---------------------------------------------------------------------------

function Wait-Ready {
    param(
        [string]$Url,
        [string]$Label,
        [int]$TimeoutSeconds = 30,
        [int]$IntervalSeconds = 2
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    Write-Host "  Waiting for $Label..." -ForegroundColor Gray -NoNewline

    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) {
                Write-Host " ready." -ForegroundColor Green
                return $true
            }
        } catch {
            # Not ready yet - retry
        }
        Start-Sleep -Seconds $IntervalSeconds
        Write-Host '.' -NoNewline -ForegroundColor Gray
    }

    Write-Host " timed out." -ForegroundColor Red
    return $false
}

# ---------------------------------------------------------------------------
# Start services in dependency order
# ---------------------------------------------------------------------------

$allOk = $true

# 1. Qdrant
if (-not (Start-ServiceWindow -Name 'Qdrant' -ScriptPath 'start-qdrant.ps1' -Description 'Vector Database')) {
    $allOk = $false
}

# Wait for Qdrant before starting dependent services.
if ($allOk) {
    $qdrantReady = Wait-Ready -Url 'http://localhost:6333/healthz' -Label 'Qdrant' -TimeoutSeconds 30
    if (-not $qdrantReady) {
        Write-Host '  Qdrant did not become ready in time. Backend may fail to connect.' -ForegroundColor Yellow
    }
}

# 2. Backend
if (-not (Start-ServiceWindow -Name 'Backend' -ScriptPath 'start-backend.ps1' -Description 'FastAPI RAG Service')) {
    $allOk = $false
}

if ($allOk) {
    $backendReady = Wait-Ready -Url 'http://localhost:8000/health' -Label 'Backend' -TimeoutSeconds 30
    if (-not $backendReady) {
        Write-Host '  Backend did not become ready in time.' -ForegroundColor Yellow
    }
}

# 3. Frontend
if (-not (Start-ServiceWindow -Name 'Frontend' -ScriptPath 'start-frontend.ps1' -Description 'Next.js UI')) {
    $allOk = $false
}

# Frontend must be truly ready on port 3000 for browser and proxy tests.
if ($allOk) {
    $frontendReady = Wait-Ready -Url 'http://localhost:3000' -Label 'Frontend' -TimeoutSeconds 45 -IntervalSeconds 2
    if (-not $frontendReady) {
        Write-Host '  Frontend did not become ready on port 3000 in time.' -ForegroundColor Yellow
    }
}

# 4. ngrok (optional - for cloud Dify access)
$ngrokReady = $false
$ngrokUrl = $null
if ($ngrokExe) {
    if (-not (Start-ServiceWindow -Name 'ngrok' -ScriptPath 'start-ngrok.ps1' -Description 'Public Tunnel')) {
        Write-Host '  ngrok window failed to launch, continuing without it.' -ForegroundColor Yellow
    } else {
        # Wait for ngrok to expose its local API, then grab the public URL.
        $ngrokReady = Wait-Ready -Url 'http://localhost:4040/api/tunnels' -Label 'ngrok API' -TimeoutSeconds 25 -IntervalSeconds 2
        if ($ngrokReady) {
            try {
                $tunnelInfo = Invoke-RestMethod -Uri 'http://localhost:4040/api/tunnels' -TimeoutSec 3
                $tunnel = $tunnelInfo.tunnels | Where-Object { $_.proto -eq 'https' } | Select-Object -First 1
                if ($tunnel) { $ngrokUrl = $tunnel.public_url }
            } catch { }
        }
    }
}

# ---------------------------------------------------------------------------
# Final status
# ---------------------------------------------------------------------------

Write-Host ''
if ($allOk) {
    Write-Host '=== All Services Started ===' -ForegroundColor Cyan
} else {
    Write-Host '=== Some Services Failed to Start ===' -ForegroundColor Red
}

Write-Host ''
Write-Host 'Service URLs:' -ForegroundColor Green
Write-Host '  Frontend:     http://localhost:3000' -ForegroundColor White
Write-Host '  Backend:      http://localhost:8000' -ForegroundColor White
Write-Host '  Qdrant:       http://localhost:6333' -ForegroundColor White
if ($ngrokUrl) {
    Write-Host "  ngrok:        $ngrokUrl" -ForegroundColor White
    Write-Host '                (Dify API endpoint - Dify auto-appends /retrieval)' -ForegroundColor Gray
}
Write-Host ''
Write-Host 'Verify with:' -ForegroundColor Yellow
Write-Host '  ./scripts/smoke-test.ps1' -ForegroundColor Gray
Write-Host '  ./scripts/retrieval-e2e-test.ps1' -ForegroundColor Gray
Write-Host ''

if (-not $allOk) {
    exit 1
}
