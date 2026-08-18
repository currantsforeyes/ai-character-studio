[CmdletBinding()]
param(
    [switch]$Release
)

$ErrorActionPreference = 'Stop'

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$desktopRoot = Join-Path $projectRoot 'apps\desktop'

if (-not (Test-Path -LiteralPath (Join-Path $desktopRoot 'node_modules'))) {
    throw "Frontend dependencies were not found at $desktopRoot\node_modules. Run npm install in apps\desktop first."
}

Push-Location $desktopRoot
try {
    if ($Release) {
        npm run tauri:build
    } else {
        npm run tauri:dev
    }
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
