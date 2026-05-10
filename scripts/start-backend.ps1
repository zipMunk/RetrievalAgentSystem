$ErrorActionPreference = 'Stop'

$backendRoot = Join-Path $PSScriptRoot '..\Backend'
$python = Join-Path $backendRoot '.venv\Scripts\python.exe'
$envFile = Join-Path $backendRoot '.env'
$appPort = 8000
$appHost = '127.0.0.1'

if (Test-Path $envFile) {
    $portLine = Get-Content -LiteralPath $envFile | Where-Object { $_ -match '^APP_PORT=' } | Select-Object -First 1
    if ($portLine -and $portLine -match '^APP_PORT=(\d+)$') {
        $appPort = [int]$Matches[1]
    }
    $hostLine = Get-Content -LiteralPath $envFile | Where-Object { $_ -match '^APP_HOST=' } | Select-Object -First 1
    if ($hostLine -and $hostLine -match '^APP_HOST=(.+)$') {
        $appHost = $Matches[1].Trim()
    }
}

$resolved = Resolve-Path $python -ErrorAction SilentlyContinue

if (-not $resolved) {
    throw 'Backend virtual environment is missing. Run scripts/setup-backend-env.ps1 first.'
}

function Stop-ProcessTree {
    param([int]$ProcessId)

    $children = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $_.ParentProcessId -eq $ProcessId }

    foreach ($child in $children) {
        Stop-ProcessTree -ProcessId ([int]$child.ProcessId)
    }

    try {
        Stop-Process -Id $ProcessId -Force -ErrorAction Stop
        Write-Host "Stopped stale backend process PID=$ProcessId" -ForegroundColor Yellow
    }
    catch {
        if (Get-Process -Id $ProcessId -ErrorAction SilentlyContinue) {
            Write-Warning "Failed to stop process ${ProcessId}: $($_.Exception.Message)"
        }
    }
}

function Wait-PortFree {
    param(
        [int]$Port,
        [int]$TimeoutSeconds = 15
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $listener) {
            return $true
        }
        Start-Sleep -Milliseconds 300
    }

    return $false
}

Push-Location $backendRoot
try {
    Get-CimInstance Win32_Process |
        Where-Object {
            $_.Name -eq 'python.exe' -and
            $_.CommandLine -match 'uvicorn app\.main:app'
        } |
        ForEach-Object {
            try {
                Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop
            }
            catch {
                Write-Warning "Failed to stop stale backend process $($_.ProcessId): $($_.Exception.Message)"
            }
        }

    do {
        $portOwner = Get-NetTCPConnection -LocalPort $appPort -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($portOwner) {
            $owner = Get-CimInstance Win32_Process -Filter "ProcessId = $($portOwner.OwningProcess)" -ErrorAction SilentlyContinue
            $ownerText = if ($owner) { "$($owner.Name) PID=$($owner.ProcessId) $($owner.CommandLine)" } else { "PID=$($portOwner.OwningProcess)" }
            Write-Host "Port $appPort is occupied by $ownerText. Stopping it before backend startup..." -ForegroundColor Yellow
            Stop-ProcessTree -ProcessId ([int]$portOwner.OwningProcess)
        }
    } while ($portOwner)

    if (-not (Wait-PortFree -Port $appPort -TimeoutSeconds 15)) {
        $owner = Get-NetTCPConnection -LocalPort $appPort -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        $ownerText = if ($owner) { "PID=$($owner.OwningProcess)" } else { "unknown process" }
        throw "Port $appPort is still in use by $ownerText after cleanup. Stop that process or set APP_PORT to another port."
    }

    & $resolved.Path -m uvicorn app.main:app --host $appHost --port $appPort --reload
}
finally {
    Pop-Location
}
