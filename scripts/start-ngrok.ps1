$ErrorActionPreference = 'Stop'

$scriptRoot = $PSScriptRoot
$repoRoot = Resolve-Path (Join-Path $scriptRoot '..')

# ---------------------------------------------------------------------------
# Locate ngrok (prefer clean install over winget's outdated version)
# ---------------------------------------------------------------------------
$ngrokExe = $null
$ngrokPath = $null
$cleanPath = "$env:LOCALAPPDATA\ngrok-tools\ngrok.exe"
if (Test-Path $cleanPath) {
    $ngrokExe = $cleanPath
    Write-Host "[INFO] Using ngrok at: $cleanPath" -ForegroundColor Gray
} else {
    $cmdResult = Get-Command ngrok -ErrorAction SilentlyContinue
    if ($cmdResult) {
        $ngrokExe = $cmdResult.Source
        # Warn if this is the old winget version (3.3.1 which fails auth)
        $verOutput = & $ngrokExe version 2>&1
        if ($verOutput -match '(\d+\.\d+\.\d+)') {
            $ver = $matches[1]
            if ([version]$ver -lt [version]"3.20.0") {
                Write-Host "[WARN] ngrok v$ver is too old (need >= 3.20.0)." -ForegroundColor Yellow
                Write-Host "  The script will download a fresh copy to $cleanPath ..." -ForegroundColor Gray
                if (-not (Test-Path (Split-Path $cleanPath -Parent))) {
                    New-Item -ItemType Directory -Path (Split-Path $cleanPath -Parent) | Out-Null
                }
                Invoke-WebRequest -Uri "https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip" -OutFile "$env:TEMP\ngrok-v3.zip"
                Expand-Archive -Path "$env:TEMP\ngrok-v3.zip" -DestinationPath (Split-Path $cleanPath -Parent) -Force
                $ngrokExe = $cleanPath
            }
        }
    }
}

if (-not $ngrokExe) {
    Write-Host '[FAIL] ngrok is not installed.' -ForegroundColor Red
    Write-Host '  Install via: winget install --id ngrok.ngrok' -ForegroundColor Gray
    Write-Host '  Then configure: ngrok config add-authtoken YOUR_TOKEN' -ForegroundColor Gray
    exit 1
}

# ---------------------------------------------------------------------------
# Check authtoken is configured
# ---------------------------------------------------------------------------
$configYml = "$env:APPDATA\..\Local\ngrok\ngrok.yml"
if (Test-Path $configYml) {
    $configContent = Get-Content -LiteralPath $configYml -Raw
    if ($configContent -notmatch 'authtoken:\s*\S+') {
        Write-Host '[FAIL] ngrok is installed but authtoken is not configured.' -ForegroundColor Red
        Write-Host '  1. Go to https://dashboard.ngrok.com/get-started/your-authtoken' -ForegroundColor Gray
        Write-Host '  2. Run: ngrok config add-authtoken YOUR_TOKEN' -ForegroundColor Gray
        exit 1
    }
} else {
    Write-Host '[FAIL] ngrok is installed but no config file found.' -ForegroundColor Red
    Write-Host '  Run: ngrok config add-authtoken YOUR_TOKEN' -ForegroundColor Gray
    exit 1
}

# ---------------------------------------------------------------------------
# Read backend port from .env
# ---------------------------------------------------------------------------
$appPort = 8000
$envFile = Join-Path $repoRoot 'Backend\.env'
if (Test-Path $envFile) {
    $portLine = Get-Content -LiteralPath $envFile | Where-Object { $_ -match '^APP_PORT=' } | Select-Object -First 1
    if ($portLine -and $portLine -match '^APP_PORT=(\d+)$') {
        $appPort = [int]$Matches[1]
    }
}

# ---------------------------------------------------------------------------
# Kill stale ngrok tunnel for this port (avoid duplicates)
# ---------------------------------------------------------------------------
try {
    $staleTunnels = Invoke-RestMethod -Uri "http://127.0.0.1:4040/api/tunnels" -TimeoutSec 2 -ErrorAction Stop
    $staleCount = ($staleTunnels.tunnels | Measure-Object).Count
    if ($staleCount -gt 0) {
        Write-Host "[INFO] Found $staleCount existing ngrok tunnel(s). Stopping stale agent..." -ForegroundColor Yellow
        Stop-Process -Name "ngrok" -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
    }
} catch {
    # No existing agent running - that's fine.
}

# ---------------------------------------------------------------------------
# Start ngrok
# ---------------------------------------------------------------------------
Write-Host "Starting ngrok tunnel to localhost:$appPort ..." -ForegroundColor Yellow

$ngrokProcess = Start-Process -FilePath $ngrokExe -ArgumentList "http", "$appPort" -WindowStyle Normal -PassThru

# ---------------------------------------------------------------------------
# Wait for ngrok to establish the tunnel and expose its API
# ---------------------------------------------------------------------------
$deadline = (Get-Date).AddSeconds(30)
$publicUrl = $null

Write-Host -NoNewline "  Establishing tunnel"
while ((Get-Date) -lt $deadline) {
    try {
        $info = Invoke-RestMethod -Uri "http://127.0.0.1:4040/api/tunnels" -TimeoutSec 2 -ErrorAction Stop
        $tunnel = $info.tunnels | Where-Object { $_.proto -eq "https" } | Select-Object -First 1
        if ($tunnel) {
            $publicUrl = $tunnel.public_url
            Write-Host " connected." -ForegroundColor Green
            break
        }
    } catch {
        # Not ready yet - retry.
    }
    Start-Sleep -Seconds 1
    Write-Host -NoNewline '.'
}

if (-not $publicUrl) {
    Write-Host " timed out." -ForegroundColor Red
    Write-Host '[FAIL] ngrok failed to establish a tunnel in time.' -ForegroundColor Red
    exit 1
}

Write-Host ''
Write-Host '=== Ngrok Tunnel Ready ===' -ForegroundColor Cyan
Write-Host "  Public URL: $publicUrl" -ForegroundColor Green
Write-Host "  Target:     http://localhost:$appPort" -ForegroundColor Gray
Write-Host ''
Write-Host 'Dify configuration:' -ForegroundColor Yellow
Write-Host "  API endpoint: $publicUrl" -ForegroundColor White
Write-Host '  (Dify auto-appends /retrieval - do NOT add it yourself)' -ForegroundColor Gray
Write-Host ''

# Keep the window open.
Read-Host 'Press Enter to stop the tunnel and close this window'
Stop-Process -Id $ngrokProcess.Id -Force -ErrorAction SilentlyContinue
