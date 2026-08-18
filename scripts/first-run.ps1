[CmdletBinding()]
param(
    [switch]$RequireNative
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$setupScript = Join-Path $projectRoot "scripts\setup.ps1"
$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
$nativePython = Join-Path $projectRoot ".venv-native\Scripts\python.exe"
$desktopRoot = Join-Path $projectRoot "apps\desktop"
$backendRoot = Join-Path $projectRoot "apps\backend"
$alembicConfig = Join-Path $backendRoot "alembic.ini"

function Test-PythonEnvironment([string]$PythonPath) {
    if (-not (Test-Path -LiteralPath $PythonPath)) { return $false }
    try {
        & $PythonPath -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" 2>$null
        return $LASTEXITCODE -eq 0
    }
    catch {
        return $false
    }
}

if (-not (Test-PythonEnvironment $venvPython)) {
    if (Test-Path -LiteralPath (Join-Path $projectRoot ".venv")) {
        throw "The existing .venv is stale or unusable. Remove it, then run .\scripts\first-run.ps1 again."
    }
    Write-Host "Preparing the local Python environment..."
    & powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File $setupScript
    if ($LASTEXITCODE -ne 0) { throw "Local Python setup failed." }
}

$npm = Get-Command npm -ErrorAction SilentlyContinue
if ($null -eq $npm) {
    throw "Node.js and npm were not found on PATH. Install Node.js 20 or newer, then run this script again."
}
$nodeModules = Join-Path $desktopRoot "node_modules"
if (-not (Test-Path -LiteralPath $nodeModules)) {
    Write-Host "Installing desktop dependencies..."
    Push-Location $desktopRoot
    try { & $npm.Source install } finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { throw "Desktop dependency installation failed." }
}

Write-Host "Applying local database migrations..."
& $venvPython -m alembic -c $alembicConfig upgrade head
if ($LASTEXITCODE -ne 0) { throw "Database migration failed." }

if ($RequireNative -and -not (Test-PythonEnvironment $nativePython)) {
    throw "The native environment is missing, stale or unusable. Recreate .venv-native with Python 3.12 and install apps\backend\requirements-native.txt before launching the GPU backend."
}

$marker = Join-Path $projectRoot ".character-studio-data\.first-run-complete"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $marker) | Out-Null
Set-Content -LiteralPath $marker -Value ("completed=" + (Get-Date).ToUniversalTime().ToString("o")) -Encoding utf8
Write-Host "Character Studio first-run setup is complete."
