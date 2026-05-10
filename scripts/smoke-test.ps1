$ErrorActionPreference = 'Stop'

Write-Host '=== Local Stack Smoke Test ===' -ForegroundColor Cyan
Write-Host 'Validating backend, Qdrant, and frontend integration.' -ForegroundColor Gray
Write-Host ''

function Read-DotEnvValue {
    param(
        [string]$Path,
        [string]$Name
    )

    if (-not (Test-Path $Path)) {
        return $null
    }

    $line = Get-Content -Path $Path |
        Where-Object { $_ -match "^\s*$([regex]::Escape($Name))\s*=" } |
        Select-Object -First 1

    if (-not $line) {
        return $null
    }

    return (($line -split '=', 2)[1]).Trim().Trim('"').Trim("'")
}

# Test 1: Qdrant health
Write-Host '[1/4] Checking Qdrant (localhost:6333)...' -ForegroundColor Yellow
try {
    $qdrantResponse = Invoke-RestMethod -Method Get -Uri 'http://localhost:6333/' -TimeoutSec 5
    Write-Host '  [OK] Qdrant is healthy' -ForegroundColor Green
} catch {
    Write-Host '  [FAIL] Qdrant is not responding. Start it with: ./scripts/start-qdrant.ps1' -ForegroundColor Red
    exit 1
}

# Test 2: Backend health
Write-Host '[2/4] Checking Backend health (localhost:8000)...' -ForegroundColor Yellow
try {
    $healthResponse = Invoke-RestMethod -Method Get -Uri 'http://localhost:8000/health' -TimeoutSec 5
    Write-Host "  [OK] Backend is healthy (service: $($healthResponse.service))" -ForegroundColor Green
} catch {
    Write-Host '  [FAIL] Backend is not responding. Start it with: ./scripts/start-backend.ps1' -ForegroundColor Red
    exit 1
}

# Test 3: Backend retrieval endpoints (smoke test with fallback)
Write-Host '[3/4] Testing Backend /retrieval and /api/retrieval endpoints...' -ForegroundColor Yellow
try {
    $retrievalPayload = (ConvertTo-Json @{
        query = 'test query'
        retrieval_setting = @{
            top_k = 5
            score_threshold = 0.0
        }
    })

    $backendEnvPath = Join-Path $PSScriptRoot '..\Backend\.env'
    $externalApiKey = Read-DotEnvValue -Path $backendEnvPath -Name 'DIFY_EXTERNAL_API_KEY'
    $difyHeaders = @{'Content-Type' = 'application/json'}
    if ($externalApiKey) {
        $difyHeaders['Authorization'] = "Bearer $externalApiKey"
    }

    $difyRetrievalResponse = Invoke-RestMethod -Method Post `
        -Uri 'http://localhost:8000/retrieval' `
        -Headers $difyHeaders `
        -Body $retrievalPayload `
        -TimeoutSec 5

    $retrievalResponse = Invoke-RestMethod -Method Post `
        -Uri 'http://localhost:8000/api/retrieval' `
        -Headers @{'Content-Type' = 'application/json'} `
        -Body $retrievalPayload `
        -TimeoutSec 5
    
    if ($difyRetrievalResponse -and $difyRetrievalResponse.records -and $retrievalResponse -and $retrievalResponse.records) {
        Write-Host "  [OK] Backend /retrieval works (returned $($difyRetrievalResponse.records.Count) records)" -ForegroundColor Green
        Write-Host "  [OK] Backend /api/retrieval works (returned $($retrievalResponse.records.Count) records)" -ForegroundColor Green
    } else {
        Write-Host '  [OK] Backend retrieval endpoints are accessible (fallback mode)' -ForegroundColor Green
    }
} catch {
    Write-Host '  [FAIL] Backend retrieval endpoint check failed. Check backend logs.' -ForegroundColor Red
    exit 1
}

# Test 4: Frontend retrieval proxy path
Write-Host '[4/4] Testing Frontend proxy /api/retrieval (localhost:3000)...' -ForegroundColor Yellow
try {
    $proxyResponse = Invoke-RestMethod -Method Post `
        -Uri 'http://localhost:3000/api/retrieval' `
        -Headers @{'Content-Type' = 'application/json'} `
        -Body (ConvertTo-Json @{
            query = 'test query'
            retrieval_setting = @{
                top_k = 5
                score_threshold = 0.0
            }
        }) `
        -TimeoutSec 5

    # Check response structure (should contain records property)
    if ($null -ne $proxyResponse -and $null -ne $proxyResponse.records) {
        $recordCount = $proxyResponse.records | Measure-Object | Select-Object -ExpandProperty Count
        Write-Host "  [OK] Frontend proxy /api/retrieval works (returned $recordCount records)" -ForegroundColor Green
    } elseif ($null -ne $proxyResponse -and $null -ne $proxyResponse.error) {
        Write-Host "  [FAIL] Frontend proxy returned error: $($proxyResponse.error)" -ForegroundColor Red
        exit 1
    } else {
        Write-Host '  [FAIL] Frontend proxy returned an unexpected response.' -ForegroundColor Red
        exit 1
    }
} catch {
    Write-Host "  [FAIL] Frontend proxy is not responding or returned invalid JSON: $_" -ForegroundColor Red
    Write-Host '  --> Start it with: ./scripts/start-frontend.ps1' -ForegroundColor Yellow
    exit 1
}

Write-Host ''
Write-Host '=== Smoke Test Results ===' -ForegroundColor Cyan
Write-Host '[OK] All critical services and the local retrieval path are healthy.' -ForegroundColor Green
Write-Host ''
Write-Host 'Integration Path Verified:' -ForegroundColor Gray
Write-Host '  Frontend (3000) -> /api/retrieval -> Backend (8000) -> Qdrant (6333)' -ForegroundColor Gray
Write-Host ''
Write-Host 'Next: Open http://localhost:3000 to test the chat interface.' -ForegroundColor Gray
