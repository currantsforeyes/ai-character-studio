[CmdletBinding()]
param(
    [string]$PythonPath,
    [switch]$SkipRuntimeBuild,
    [switch]$SkipDesktopBuild
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$desktopRoot = Join-Path $projectRoot "apps\desktop"
$resourceRoot = Join-Path $desktopRoot "src-tauri\resources"
$runtimeRoot = Join-Path $resourceRoot "character-studio-runtime"
$runtimeExecutable = Join-Path $runtimeRoot "character-studio-runtime.exe"
$runtimeBuildScript = Join-Path $PSScriptRoot "build-windows-runtime.ps1"

if (-not $SkipRuntimeBuild) {
    $runtimeBuildArguments = @{ OutputRoot = $resourceRoot }
    if ($PythonPath) {
        $runtimeBuildArguments.PythonPath = $PythonPath
    }
    & $runtimeBuildScript @runtimeBuildArguments
    if ($LASTEXITCODE -ne 0) {
        throw "The frozen Character Studio runtime failed to stage."
    }
}

if (-not (Test-Path -LiteralPath $runtimeExecutable -PathType Leaf)) {
    throw "The staged runtime was not found at $runtimeExecutable. Build it first or omit -SkipRuntimeBuild."
}
if (-not (Test-Path -LiteralPath (Join-Path $runtimeRoot "_internal") -PathType Container)) {
    throw "The staged runtime is incomplete because its _internal dependency directory is missing."
}

$runtimeFiles = Get-ChildItem -LiteralPath $runtimeRoot -Recurse -File
$runtimeBytes = ($runtimeFiles | Measure-Object Length -Sum).Sum
Write-Host ("Staged Character Studio runtime: {0:N2} GiB across {1} files" -f ($runtimeBytes / 1GB), $runtimeFiles.Count)

if ($SkipDesktopBuild) {
    Write-Host "Desktop compilation skipped; the packaged runtime resources are ready."
    return
}

$cargo = Get-Command cargo.exe -ErrorAction SilentlyContinue
if (-not $cargo) {
    $cargoBin = Join-Path (Join-Path $env:USERPROFILE ".cargo") "bin"
    if (Test-Path -LiteralPath (Join-Path $cargoBin "cargo.exe") -PathType Leaf) {
        $env:PATH = $cargoBin + ";" + $env:PATH
        $cargo = Get-Command cargo.exe -ErrorAction SilentlyContinue
    }
}
if (-not $cargo) {
    throw "cargo.exe was not found. Rust is required only on the build machine."
}

$npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $npm) {
    throw "npm.cmd was not found. Node.js is required only on the build machine."
}

Push-Location $desktopRoot
try {
    & $npm.Source run tauri:build
    if ($LASTEXITCODE -ne 0) {
        throw "The Tauri desktop build failed."
    }
}
finally {
    Pop-Location
}

Write-Host "Character Studio desktop build completed with the frozen runtime staged for Tauri resource bundling."
