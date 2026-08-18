[CmdletBinding()]
param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8787,

    [switch]$Reload
)

$ErrorActionPreference = 'Stop'

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$backendRoot = Join-Path $projectRoot 'apps\backend'
$nativePythonPath = Join-Path $projectRoot '.venv-native\Scripts\python.exe'
$backendPackagePath = Join-Path $backendRoot 'character_studio_backend'
$defaultIdentityAdapterPath = Join-Path $projectRoot 'model-cache\ip-adapter-plus-sdxl'
if (-not $env:CHARACTER_STUDIO_NATIVE_IDENTITY_ADAPTER_PATH -and (Test-Path -LiteralPath $defaultIdentityAdapterPath)) {
    $env:CHARACTER_STUDIO_NATIVE_IDENTITY_ADAPTER_PATH = $defaultIdentityAdapterPath
    Write-Host "Using native identity adapter at $defaultIdentityAdapterPath"
}
$alembicConfigPath = Join-Path $backendRoot 'alembic.ini'

if (-not (Test-Path -LiteralPath $nativePythonPath)) {
    throw "The native environment was not found at $nativePythonPath. Create it and install the native requirements first."
}
try {
    & $nativePythonPath -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)" 2>$null
}
catch {
    throw "The native environment is stale or unusable. Recreate .venv-native with Python 3.12 and install the native requirements."
}
if ($LASTEXITCODE -ne 0) {
    throw "The native environment must use Python 3.12. Recreate .venv-native and install the native requirements."
}
if (-not (Test-Path -LiteralPath $backendPackagePath)) {
    throw "The backend package was not found at $backendPackagePath."
}

Write-Host 'Verifying native CUDA runtime.'
& $nativePythonPath -c "import torch; raise SystemExit(0 if torch.cuda.is_available() else 1)"
if ($LASTEXITCODE -ne 0) { throw 'PyTorch CUDA is not available in .venv-native.' }

Write-Host 'Applying database migrations.'
& $nativePythonPath -m alembic -c $alembicConfigPath upgrade head
if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }

$uvicornArguments = @(
    '-m', 'uvicorn', 'character_studio_backend.main:app',
    '--app-dir', $backendRoot, '--host', '127.0.0.1', '--port', $Port.ToString()
)
if ($Reload) { $uvicornArguments += '--reload' }

Write-Host "Starting native Character Studio backend at http://127.0.0.1:$Port"
Write-Host 'Press Ctrl+C to stop the backend.'
& $nativePythonPath @uvicornArguments
exit $LASTEXITCODE
