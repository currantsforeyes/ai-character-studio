[CmdletBinding()]
param(
    [string]$PythonPath,
    [string]$OutputRoot
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$defaultPython = Join-Path $projectRoot ".venv-native\Scripts\python.exe"
$resolvedPython = if ($PythonPath) { $PythonPath } else { $defaultPython }
$specPath = Join-Path $projectRoot "apps\backend\packaging\character_studio_runtime.spec"
$resolvedOutput = if ($OutputRoot) {
    [System.IO.Path]::GetFullPath($OutputRoot)
} else {
    Join-Path $projectRoot "artifacts\runtime-spike"
}
$workPath = Join-Path $projectRoot "build\pyinstaller-runtime"

if (-not (Test-Path -LiteralPath $resolvedPython -PathType Leaf)) {
    throw "The packaging Python runtime was not found at $resolvedPython. Build from a Python 3.12 native environment with apps\backend\requirements-packaging.txt installed."
}
if (-not (Test-Path -LiteralPath $specPath -PathType Leaf)) {
    throw "The PyInstaller specification was not found at $specPath."
}

& $resolvedPython -c "import PyInstaller, torch, diffusers; print(f'Python packaging runtime ready; torch={torch.__version__}; diffusers={diffusers.__version__}')"
if ($LASTEXITCODE -ne 0) {
    throw "The selected Python environment is missing packaging or native runtime dependencies."
}

New-Item -ItemType Directory -Force -Path $resolvedOutput | Out-Null
New-Item -ItemType Directory -Force -Path $workPath | Out-Null

$pyInstallerArguments = @(
    "--noconfirm",
    "--clean",
    "--distpath", $resolvedOutput,
    "--workpath", $workPath,
    $specPath
)
& $resolvedPython -m PyInstaller @pyInstallerArguments
if ($LASTEXITCODE -ne 0) {
    throw "The Character Studio runtime bundle failed to build."
}

$runtimeExecutable = Join-Path $resolvedOutput "character-studio-runtime\character-studio-runtime.exe"
if (-not (Test-Path -LiteralPath $runtimeExecutable -PathType Leaf)) {
    throw "The expected frozen runtime was not produced at $runtimeExecutable."
}

& $runtimeExecutable --help
if ($LASTEXITCODE -ne 0) {
    throw "The frozen runtime was produced but its command surface failed."
}

$hash = (Get-FileHash -LiteralPath $runtimeExecutable -Algorithm SHA256).Hash.ToLowerInvariant()
Write-Host "Self-contained runtime spike created:"
Write-Host "  $runtimeExecutable"
Write-Host "  sha256=$hash"
