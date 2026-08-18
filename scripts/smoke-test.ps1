[CmdletBinding()]
param(
    [string]$BaseUrl = 'http://127.0.0.1:8787',

    [ValidateRange(1, 300)]
    [int]$TimeoutSeconds = 30
)

$ErrorActionPreference = 'Stop'
$apiRoot = $BaseUrl.TrimEnd('/') + '/api/v1'

function Invoke-JsonRequest {
    param(
        [Parameter(Mandatory)]
        [ValidateSet('Get', 'Post')]
        [string]$Method,

        [Parameter(Mandatory)]
        [string]$Uri,

        [object]$Body
    )

    $params = @{
        Method = $Method
        Uri = $Uri
    }
    if ($null -ne $Body) {
        $params.ContentType = 'application/json'
        $params.Body = $Body | ConvertTo-Json -Depth 8
    }
    Invoke-RestMethod @params
}

$health = Invoke-JsonRequest -Method Get -Uri "$apiRoot/health"
if ($health.status -ne 'ok') {
    throw "Health check returned an unexpected status: $($health.status)"
}

$name = "Smoke Character $(Get-Date -Format 'yyyyMMdd-HHmmss')"
$character = Invoke-JsonRequest -Method Post -Uri "$apiRoot/characters" -Body @{
    name = $name
    description = 'Created by the Character Studio smoke test.'
}

$reference = Invoke-JsonRequest -Method Post -Uri "$apiRoot/characters/$($character.id)/references" -Body @{
    source_path = 'smoke-test://identity-reference'
    label = 'Smoke identity reference'
}

$job = Invoke-JsonRequest -Method Post -Uri "$apiRoot/generations" -Body @{
    character_id = $character.id
    prompt = 'A calm editorial portrait in soft studio light.'
    template = 'character_portrait'
    seed = 424242
}

$deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
do {
    Start-Sleep -Milliseconds 150
    $job = Invoke-JsonRequest -Method Get -Uri "$apiRoot/jobs/$($job.id)"
    if ($job.status -in @('failed', 'cancelled')) {
        throw "Generation job $($job.id) ended with status '$($job.status)': $($job.error)"
    }
} while ($job.status -ne 'complete' -and [DateTime]::UtcNow -lt $deadline)

if ($job.status -ne 'complete') {
    throw "Generation job $($job.id) did not complete within $TimeoutSeconds seconds."
}

foreach ($path in @($job.asset.preview_path, $job.asset.manifest_path)) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Expected generated artifact was not found: $path"
    }
}

Write-Host "Smoke test passed: character $($character.id), reference $($reference.id), job $($job.id)"
Write-Host "Preview: $($job.asset.preview_path)"
Write-Host "Manifest: $($job.asset.manifest_path)"

