$ErrorActionPreference = 'Stop'

Push-Location (Join-Path $PSScriptRoot '..\my-app')
try {
    npm run dev
}
finally {
    Pop-Location
}
