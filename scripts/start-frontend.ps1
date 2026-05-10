$ErrorActionPreference = 'Stop'

Push-Location (Join-Path $PSScriptRoot '..\my-app')
try {
    $projectRoot = (Get-Location).Path
    Get-CimInstance Win32_Process |
        Where-Object {
            $_.Name -eq 'node.exe' -and
            $_.CommandLine -match 'next\\dist\\bin\\next' -and
            $_.CommandLine -like "*$projectRoot*"
        } |
        ForEach-Object {
            try {
                Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop
            }
            catch {
                Write-Warning "Failed to stop stale frontend process $($_.ProcessId): $($_.Exception.Message)"
            }
        }

    npm exec next dev -- -p 3000
}
finally {
    Pop-Location
}
