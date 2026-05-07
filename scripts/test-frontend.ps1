$ErrorActionPreference = 'Stop'

Push-Location (Join-Path $PSScriptRoot '..\my-app')
try {
    npm run lint
}
finally {
    Pop-Location
}
