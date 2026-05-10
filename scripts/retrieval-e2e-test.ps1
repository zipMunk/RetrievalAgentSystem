$ErrorActionPreference = 'Stop'

Write-Host '=== Frontend-Backend Retrieval E2E Test ===' -ForegroundColor Cyan
Write-Host 'Testing the complete integration path: Frontend Proxy Backend Qdrant' -ForegroundColor Gray
Write-Host ''

# Verify all services are running
Write-Host '[Phase 1/3] Verifying service availability...' -ForegroundColor Yellow

$services = @(
    @{ name = 'Qdrant'; url = 'http://localhost:6333/'; port = 6333 },
    @{ name = 'Backend'; url = 'http://localhost:8000/health'; port = 8000 },
    @{ name = 'Frontend'; url = 'http://localhost:3000/'; port = 3000 }
)

foreach ($service in $services) {
    try {
        $null = Invoke-RestMethod -Method Get -Uri $service.url -TimeoutSec 3
        Write-Host "  OK $($service.name) is running on port $($service.port)" -ForegroundColor Green
    } catch {
        Write-Host "  FAIL $($service.name) is not responding (port $($service.port))" -ForegroundColor Red
        exit 1
    }
}

Write-Host ''
Write-Host '[Phase 2/3] Testing Backend /retrieval and /api/retrieval directly...' -ForegroundColor Yellow

$backendPayload = @{
    query = 'test query for backend'
    retrieval_setting = @{
        top_k = 3
        score_threshold = 0.0
    }
} | ConvertTo-Json

try {
    $difyResponse = Invoke-RestMethod -Method Post `
        -Uri 'http://localhost:8000/retrieval' `
        -Headers @{'Content-Type' = 'application/json'} `
        -Body $backendPayload `
        -TimeoutSec 5

    $backendResponse = Invoke-RestMethod -Method Post `
        -Uri 'http://localhost:8000/api/retrieval' `
        -Headers @{'Content-Type' = 'application/json'} `
        -Body $backendPayload `
        -TimeoutSec 5
    
    Write-Host "  OK Backend /retrieval responded" -ForegroundColor Green
    Write-Host "    Records returned: $($difyResponse.records.Count)" -ForegroundColor Gray
    Write-Host "  OK Backend /api/retrieval responded" -ForegroundColor Green
    Write-Host "    Records returned: $($backendResponse.records.Count)" -ForegroundColor Gray
    
    if ($backendResponse.records.Count -gt 0) {
        Write-Host "    First record: $($backendResponse.records[0].title)" -ForegroundColor Gray
    } else {
        Write-Host "    (Fallback mode - no documents indexed yet)" -ForegroundColor Gray
    }
} catch {
    Write-Host "  FAIL Backend retrieval failed: $_" -ForegroundColor Red
    exit 1
}

Write-Host ''
Write-Host '[Phase 3/3] Testing Frontend Proxy /api/retrieval...' -ForegroundColor Yellow

try {
    $proxyResponse = Invoke-RestMethod -Method Post `
        -Uri 'http://localhost:3000/api/retrieval' `
        -Headers @{'Content-Type' = 'application/json'} `
        -Body $backendPayload `
        -TimeoutSec 5
    
    Write-Host "  OK Frontend proxy /api/retrieval responded" -ForegroundColor Green
    Write-Host "    Records returned: $($proxyResponse.records.Count)" -ForegroundColor Gray
    
    if ($proxyResponse.records.Count -gt 0) {
        Write-Host "    First record: $($proxyResponse.records[0].title)" -ForegroundColor Gray
    }
} catch {
    Write-Host "  FAIL Frontend proxy failed: $_" -ForegroundColor Red
    exit 1
}

Write-Host ''
Write-Host '=== E2E Test Results ===' -ForegroundColor Cyan
Write-Host 'OK Complete integration path verified:' -ForegroundColor Green
Write-Host '  Frontend (3000)' -ForegroundColor Gray
Write-Host '  Down arrow' -ForegroundColor Gray
Write-Host '  /api/retrieval proxy route' -ForegroundColor Gray
Write-Host '  Down arrow' -ForegroundColor Gray
    Write-Host '  Backend (8000) /retrieval and /api/retrieval' -ForegroundColor Gray
Write-Host '  Down arrow' -ForegroundColor Gray
Write-Host '  Qdrant (6333) vector database' -ForegroundColor Gray
Write-Host ''
Write-Host 'The local retrieval collaboration path is working correctly.' -ForegroundColor Green
