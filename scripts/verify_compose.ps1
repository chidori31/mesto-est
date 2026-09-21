param([string]$Project = ('mesto-m11-verify-' + (Get-Date -Format 'yyyyMMddHHmmss')))
$originalLocation = Get-Location
try {
$ErrorActionPreference = 'Stop'
if ($Project -notmatch '^mesto-m11-verify-[a-z0-9-]+$') { throw 'Use a dedicated verification project' }
Set-Location (Split-Path $PSScriptRoot -Parent)

function Compose {
    Write-Host ('docker compose -p ' + $Project + ' ' + ($args -join ' '))
    & docker compose -p $Project @args
    if ($LASTEXITCODE -ne 0) { throw "Compose failed: $args" }
}
function State {
    $json = & docker compose -p $Project exec -T backend python -m mesto_est.demo status
    if ($LASTEXITCODE -ne 0) { throw 'Status failed' }
    return ($json | ConvertFrom-Json)
}
function Fingerprint {
    $snapshot = [ordered]@{}
    foreach ($table in @('booking', 'pass', 'check_in', 'notification_outbox')) {
        # Compare full persisted rows without printing pass credentials or message payloads.
        $sql = "SELECT md5(COALESCE(jsonb_agg(to_jsonb(t) ORDER BY id)::text, '[]')) FROM $table AS t"
        $hash = & docker compose -p $Project exec -T postgres psql -U mesto -d mesto_demo -Atc $sql
        if ($LASTEXITCODE -ne 0) { throw "Persistence fingerprint failed: $table" }
        $snapshot[$table] = $hash.Trim()
    }
    return ($snapshot | ConvertTo-Json -Compress)
}
function Assert($Condition, $Message) {
    if (-not $Condition) { throw $Message }
    Write-Host "PASS: $Message"
}

# No deletion of volumes. A unique project gives a genuinely empty database.
$existing = & docker volume ls --filter "label=com.docker.compose.project=$Project" --format '{{.Name}}'
if ($LASTEXITCODE -ne 0) { throw 'Docker engine unavailable' }
if ($existing) { throw 'Project already has a volume; choose a fresh verification project' }
try {
    $pull = [Diagnostics.Stopwatch]::StartNew()
    foreach ($image in @(
        'python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c',
        'node:24.18.0-alpine@sha256:a0b9bf06e4e6193cf7a0f58816cc935ff8c2a908f81e6f1a95432d679c54fbfd',
        'postgres:17.9-alpine@sha256:c7526c0f6c3f30260a563d7bcf8ad778effac59a44f8ffa86678c35418338609'
    )) {
        & docker pull $image
        if ($LASTEXITCODE -ne 0) { throw "Pull failed: $image" }
    }
    Write-Host ('BASE_PULL_SECONDS=' + [math]::Round($pull.Elapsed.TotalSeconds, 2))
    $cold = [Diagnostics.Stopwatch]::StartNew()
    Compose build --no-cache backend
    $cold.Stop()
    Write-Host ('COLD_BUILD_SECONDS=' + [math]::Round($cold.Elapsed.TotalSeconds, 2))
    Assert ($cold.Elapsed.TotalSeconds -le 300) 'Cold build <= 300 seconds'
    $warm = [Diagnostics.Stopwatch]::StartNew()
    Compose build backend
    Write-Host ('WARM_BUILD_SECONDS=' + [math]::Round($warm.Elapsed.TotalSeconds, 2))
    Compose up --build -d --wait --wait-timeout 120
    $address = & docker compose -p $Project port backend 8000
    if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve published backend port' }
    foreach ($path in @('health', 'ready', 'miniapp/')) {
        Assert ((Invoke-WebRequest "http://$address/$path").StatusCode -eq 200) $path
    }
    Compose exec -T backend python -m alembic current
    $seed = State
    Assert ($seed.confirmed -eq 1 -and $seed.waiting -eq 1) 'Initial seed A confirmed / B waiting'
    Compose exec -T backend python -m mesto_est.demo scenario
    $completed = State
    Assert ($completed.confirmed -eq 1 -and $completed.checked_in -eq 1 -and $completed.active_offers -eq 0) 'Main domain scenario'
    $completedRows = Fingerprint
    Compose restart postgres backend worker
    Compose up -d --wait --wait-timeout 120
    $after = State
    Assert (($after | ConvertTo-Json -Compress) -eq ($completed | ConvertTo-Json -Compress)) 'Restart persistence'
    Assert ((Fingerprint) -eq $completedRows) 'Booking/pass/check-in/outbox rows preserved after restart'
    Compose exec -T backend python -m mesto_est.demo reset --organization $seed.organization_id --run-id ([guid]::NewGuid().ToString())
    $reset = State
    Assert ($reset.session_id -ne $seed.session_id -and $reset.confirmed -eq 1 -and $reset.waiting -eq 1 -and $reset.checked_in -eq 0) 'Safe demo reset'
    $resetRows = Fingerprint
    Compose down
    Compose up --build -d --wait --wait-timeout 120
    $second = State
    Assert (($second | ConvertTo-Json -Compress) -eq ($reset | ConvertTo-Json -Compress)) 'Second start preserves seed'
    Assert ((Fingerprint) -eq $resetRows) 'Booking/pass/check-in/outbox rows preserved after down/up'
    $workerId = & docker compose -p $Project ps -q worker
    if ($LASTEXITCODE -ne 0 -or -not $workerId) { throw 'Worker missing' }
    $workerState = & docker inspect --format '{{.State.Running}}:{{.RestartCount}}' $workerId
    if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect worker' }
    Assert ($workerState -eq 'true:0') 'Worker running without crash restart'
    Compose ps -a
} finally {
    Compose down
    Write-Host "Volume retained for inspection: project $Project (no down -v used)."
}
} finally {
    Set-Location $originalLocation
}
