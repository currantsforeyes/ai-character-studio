[CmdletBinding()]
param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8787,

    [switch]$Reload
)

$ErrorActionPreference = 'Stop'

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$backendRoot = Join-Path $projectRoot 'apps\backend'
$venvPythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
$backendPackagePath = Join-Path $backendRoot 'character_studio_backend'
$alembicConfigPath = Join-Path $backendRoot 'alembic.ini'

if (-not (Test-Path -LiteralPath $venvPythonPath)) {
    throw "The project virtual environment was not found at $venvPythonPath. Run .\scripts\setup.ps1 first."
}

try {
    & $venvPythonPath -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" 2>$null
}
catch {
    throw "The project virtual environment is stale or unusable. Remove .venv and run .\scripts\setup.ps1 again."
}
if ($LASTEXITCODE -ne 0) {
    throw "The project virtual environment is stale or uses an unsupported Python version. Remove .venv and run .\scripts\setup.ps1 again."
}

if (-not (Test-Path -LiteralPath $backendPackagePath)) {
    throw "The backend package was not found at $backendPackagePath."
}

if (-not (Test-Path -LiteralPath $alembicConfigPath)) {
    throw "The Alembic configuration was not found at $alembicConfigPath."
}

Write-Host 'Applying database migrations.'
& $venvPythonPath -m alembic -c $alembicConfigPath upgrade head
if ($LASTEXITCODE -ne 0) {
    throw 'Database migration failed.'
}

$uvicornArguments = @(
    '-m',
    'uvicorn',
    'character_studio_backend.main:app',
    '--app-dir',
    $backendRoot,
    '--host',
    '127.0.0.1',
    '--port',
    $Port.ToString()
)

if ($Reload) {
    $uvicornArguments += '--reload'
}

Write-Host "Starting Character Studio backend at http://127.0.0.1:$Port"
Write-Host 'Press Ctrl+C to stop the backend.'

& $venvPythonPath @uvicornArguments
exit $LASTEXITCODE
