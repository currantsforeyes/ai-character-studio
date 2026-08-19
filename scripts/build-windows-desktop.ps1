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
$releaseRoot = Join-Path $desktopRoot "src-tauri\target\release"
$wixRoot = Join-Path $releaseRoot "wix\x64"
$wixOutputMsi = Join-Path $wixRoot "output.msi"
$wixOutputPdb = Join-Path $wixRoot "output.wixpdb"
$installerRoot = Join-Path $releaseRoot "bundle\msi"

function Get-ExternalMsiCabinets {
    param(
        [Parameter(Mandatory)]
        [string]$MsiPath
    )

    $windowsInstaller = $null
    $database = $null
    $view = $null
    $record = $null
    $cabinets = [System.Collections.Generic.List[string]]::new()
    try {
        $windowsInstaller = New-Object -ComObject WindowsInstaller.Installer
        $database = $windowsInstaller.GetType().InvokeMember(
            "OpenDatabase",
            "InvokeMethod",
            $null,
            $windowsInstaller,
            @($MsiPath, 0)
        )
        $tick = [char]96
        $query = "SELECT " + $tick + "Cabinet" + $tick + " FROM " + $tick + "Media" + $tick + " ORDER BY " + $tick + "DiskId" + $tick
        $view = $database.OpenView($query)
        [void]$view.Execute()
        while ($record = $view.Fetch()) {
            $cabinet = $record.StringData(1)
            if ($cabinet -and -not $cabinet.StartsWith("#")) {
                [void]$cabinets.Add($cabinet)
            }
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($record)
            $record = $null
        }
        [void]$view.Close()
    }
    finally {
        if ($record) {
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($record)
        }
        if ($view) {
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($view)
        }
        if ($database) {
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($database)
        }
        if ($windowsInstaller) {
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($windowsInstaller)
        }
    }

    return $cabinets.ToArray()
}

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

if (Test-Path -LiteralPath $wixRoot -PathType Container) {
    Get-ChildItem -LiteralPath $wixRoot -Filter "cs*.cab" -File -ErrorAction SilentlyContinue |
        Remove-Item -Force
}
foreach ($staleOutput in @($wixOutputMsi, $wixOutputPdb)) {
    Remove-Item -LiteralPath $staleOutput -Force -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path $installerRoot | Out-Null
Get-ChildItem -LiteralPath $installerRoot -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Extension -eq ".msi" -or $_.Name -like "cs*.cab" } |
    Remove-Item -Force

$buildStarted = Get-Date
Push-Location $desktopRoot
try {
    & $npm.Source run tauri:build
    $tauriExitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}

if (-not (Test-Path -LiteralPath $wixOutputMsi -PathType Leaf)) {
    throw "The Tauri desktop build failed with exit code $tauriExitCode and did not produce a linkable MSI."
}
$wixInstaller = Get-Item -LiteralPath $wixOutputMsi
if ($wixInstaller.LastWriteTime -lt $buildStarted.AddSeconds(-2)) {
    throw "The WiX output predates this build and cannot be used."
}
if ($wixInstaller.Length -lt 1MB) {
    throw "The WiX output is too small to be a valid Character Studio MSI."
}

try {
    $requiredCabinetNames = @(Get-ExternalMsiCabinets -MsiPath $wixInstaller.FullName)
}
catch {
    throw "The generated MSI database could not be opened: $($_.Exception.Message)"
}
if ($requiredCabinetNames.Count -eq 0) {
    throw "The generated MSI does not declare the required external cabinet payload."
}

$splitCabinets = @()
foreach ($cabinetName in $requiredCabinetNames) {
    $cabinetPath = Join-Path $wixRoot $cabinetName
    if (-not (Test-Path -LiteralPath $cabinetPath -PathType Leaf)) {
        throw "The generated MSI references a missing cabinet: $cabinetName"
    }
    $cabinet = Get-Item -LiteralPath $cabinetPath
    if ($cabinet.Length -eq 0 -or $cabinet.LastWriteTime -lt $buildStarted.AddSeconds(-2)) {
        throw "The generated MSI cabinet is empty or stale: $cabinetName"
    }
    $splitCabinets += $cabinet
}

if ($tauriExitCode -ne 0) {
    Write-Warning "Tauri's WiX linker returned exit code $tauriExitCode after producing a complete MSI media set. Continuing with the validated MSI database and all referenced cabinets."
}

$tauriConfig = Get-Content -LiteralPath (Join-Path $desktopRoot "src-tauri\tauri.conf.json") -Raw |
    ConvertFrom-Json
$installerName = "{0}_{1}_x64_en-US.msi" -f $tauriConfig.productName, $tauriConfig.version
$installerPath = Join-Path $installerRoot $installerName
Copy-Item -LiteralPath $wixInstaller.FullName -Destination $installerPath -Force
$installer = Get-Item -LiteralPath $installerPath

foreach ($cabinet in $splitCabinets) {
    Copy-Item -LiteralPath $cabinet.FullName -Destination (Join-Path $installerRoot $cabinet.Name) -Force
}

$distributionFiles = @(Get-ChildItem -LiteralPath $installerRoot -File)
if ($distributionFiles.Count -ne ($requiredCabinetNames.Count + 1)) {
    throw "The offline MSI distribution has an unexpected file count."
}
$distributionBytes = ($distributionFiles | Measure-Object Length -Sum).Sum
Write-Host ("Offline MSI distribution: {0:N2} GiB across {1} files" -f ($distributionBytes / 1GB), $distributionFiles.Count)
Write-Host "  $($installer.FullName)"

Write-Host "Character Studio desktop build completed with the frozen runtime staged for Tauri resource bundling."
