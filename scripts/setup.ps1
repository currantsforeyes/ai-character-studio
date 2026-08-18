[CmdletBinding()]
param(
    [switch]$SkipBackendDependencies
)

$ErrorActionPreference = 'Stop'

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$venvPath = Join-Path $projectRoot '.venv'
$venvPythonPath = Join-Path $venvPath 'Scripts\python.exe'
$requirementsPath = Join-Path $projectRoot 'apps\backend\requirements.txt'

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

$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if ($null -eq $pythonCommand) {
    throw 'Python was not found on PATH. Install Python 3.12 or newer, then run this script again.'
}

$pythonVersion = (& $pythonCommand.Source -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')").Trim()
& $pythonCommand.Source -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)"
if ($LASTEXITCODE -ne 0) {
    throw "Python 3.12 or newer is required. Detected Python $pythonVersion."
}

Write-Host "Using Python $pythonVersion from $($pythonCommand.Source)"

if (-not (Test-Path -LiteralPath $venvPythonPath)) {
    if (Test-Path -LiteralPath $venvPath) {
        throw "The existing virtual-environment path is incomplete: $venvPath"
    }

    Write-Host "Creating virtual environment at $venvPath"
    & $pythonCommand.Source -m venv $venvPath
}
else {
    if (-not (Test-PythonEnvironment $venvPythonPath)) {
        throw "The existing virtual environment is stale or unusable: $venvPath. Remove that folder and run this setup script again."
    }
    Write-Host "Using existing virtual environment at $venvPath"
}

if (-not (Test-PythonEnvironment $venvPythonPath)) {
    throw "Virtual environment creation did not produce $venvPythonPath"
}

if ($SkipBackendDependencies) {
    Write-Host 'Skipping backend dependency installation.'
}
elseif (Test-Path -LiteralPath $requirementsPath) {
    Write-Host "Installing backend dependencies from $requirementsPath"
    & $venvPythonPath -m pip install -r $requirementsPath
    if ($LASTEXITCODE -ne 0) {
        throw 'Backend dependency installation failed.'
    }
}
else {
    Write-Host 'Backend dependency manifest is not present yet; skipping dependency installation.'
}

Write-Host ''
Write-Host 'Character Studio development environment is ready.'
Write-Host 'To activate it in the current PowerShell session, run:'
Write-Host '  .\.venv\Scripts\Activate.ps1'
