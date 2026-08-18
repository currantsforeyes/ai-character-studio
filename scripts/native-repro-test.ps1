[CmdletBinding()]
param(
    [string]$BaseUrl = "http://127.0.0.1:8787/api/v1",
    [int]$Seed = 12345,
    [int]$TimeoutSeconds = 900
)

$ErrorActionPreference = "Stop"
$headers = @{ Accept = "application/json" }

function Invoke-JsonPost([string]$Uri, [hashtable]$Body) {
    Invoke-RestMethod -Method Post -Uri $Uri -Headers $headers -ContentType "application/json" -Body ($Body | ConvertTo-Json -Depth 10)
}

function Wait-WorkerReady {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        $status = Invoke-RestMethod -Method Get -Uri "$BaseUrl/runtime/worker" -Headers $headers
        if ($status.state -eq "ready") { return $status }
        Start-Sleep -Seconds 2
    } while ((Get-Date) -lt $deadline)
    throw "Worker did not become ready before the timeout. Last state: $($status.state)"
}

function Wait-JobComplete([string]$JobId) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        $job = Invoke-RestMethod -Method Get -Uri "$BaseUrl/jobs/$JobId" -Headers $headers
        if ($job.status -eq "complete") { return $job }
        if ($job.status -in @("failed", "cancelled", "interrupted")) {
            throw "Generation job $JobId ended with status '$($job.status)': $($job.error)"
        }
        Start-Sleep -Seconds 5
    } while ((Get-Date) -lt $deadline)
    throw "Generation job $JobId did not complete before the timeout."
}

$health = Invoke-RestMethod -Method Get -Uri "$BaseUrl/health" -Headers $headers
if ($health.status -ne "ok") { throw "Backend health check failed." }

Invoke-JsonPost "$BaseUrl/runtime/worker/start" @{ runtime_id = "torch-cuda" } | Out-Null
Wait-WorkerReady | Out-Null
$model = Invoke-JsonPost "$BaseUrl/runtime/model/load" @{
    model_id = "native-image-placeholder"
    execution_mode = "cuda"
}
if ($model.state -ne "loaded") { throw "Native model did not load: $($model.message)" }

$character = Invoke-JsonPost "$BaseUrl/characters" @{
    name = "Reproducibility Test $(Get-Date -Format 'yyyyMMdd-HHmmss')"
    description = "Milestone 5 same-seed verification"
}
$payload = @{
    character_id = $character.id
    prompt = "studio portrait, neutral background, consistent lighting"
    template = "character_portrait"
    seed = $Seed
    aspect_ratio = "1:1"
    quality_profile = "fast"
}

$first = Invoke-JsonPost "$BaseUrl/generations" $payload
$first = Wait-JobComplete $first.id
$second = Invoke-JsonPost "$BaseUrl/generations" $payload
$second = Wait-JobComplete $second.id

$firstHash = (Get-FileHash -LiteralPath $first.asset.preview_path -Algorithm SHA256).Hash
$secondHash = (Get-FileHash -LiteralPath $second.asset.preview_path -Algorithm SHA256).Hash
$firstManifest = Get-Content -LiteralPath $first.asset.manifest_path -Raw | ConvertFrom-Json
$secondManifest = Get-Content -LiteralPath $second.asset.manifest_path -Raw | ConvertFrom-Json

foreach ($manifest in @($firstManifest, $secondManifest)) {
    if ($manifest.seed -ne $Seed -or $manifest.width -ne 768 -or $manifest.height -ne 768 -or $manifest.steps -ne 20) {
        throw "Generation metadata assertion failed."
    }
}
if ($firstHash -ne $secondHash) { throw "Same-seed reproducibility failed: $firstHash versus $secondHash" }

[pscustomobject]@{
    status = "passed"
    seed = $Seed
    width = 768
    height = 768
    steps = 20
    first_job = $first.id
    second_job = $second.id
    sha256 = $firstHash
    preview_paths = @($first.asset.preview_path, $second.asset.preview_path)
} | ConvertTo-Json -Depth 5