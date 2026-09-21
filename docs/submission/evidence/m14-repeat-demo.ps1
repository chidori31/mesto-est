$ErrorActionPreference = 'Stop'
$project = 'mesto-m11-verify-m14-release'
$repo = Join-Path $PSScriptRoot '../../..'
Set-Location $repo
function Compose {
    & docker compose -p $project @args
    if ($LASTEXITCODE -ne 0) { throw "Compose command failed: $args" }
}
$results = @()
try {
    Compose up --build -d --wait --wait-timeout 120
    for ($run = 1; $run -le 3; $run++) {
        $resetWatch = [Diagnostics.Stopwatch]::StartNew()
        Compose exec -T backend python -m mesto_est.demo reset --organization 3f3f7aea-e160-576a-9a7c-8b2bcd59ba9b | Out-Null
        $resetWatch.Stop()
        $initial = (Compose exec -T backend python -m mesto_est.demo status | ConvertFrom-Json)
        if ($initial.confirmed -ne 1 -or $initial.waiting -ne 1 -or $initial.checked_in -ne 0) { throw 'Bad reset state' }
        $watch = [Diagnostics.Stopwatch]::StartNew()
        $completed = (Compose exec -T backend python -m mesto_est.demo scenario | ConvertFrom-Json)
        $watch.Stop()
        if ($completed.confirmed -ne 1 -or $completed.checked_in -ne 1 -or $completed.active_offers -ne 0 -or -not $completed.duplicate_checkin_reused) { throw 'Bad scenario state' }
        $sid = [guid]$completed.session_id
        $query = @"
SELECT json_build_object(
'organization',(SELECT o.name FROM organization o JOIN event_session s ON s.organization_id=o.id WHERE s.id='$sid'),
'venue',(SELECT v.name FROM venue v JOIN event_session s ON s.venue_id=v.id WHERE s.id='$sid'),
'title',(SELECT title FROM event_session WHERE id='$sid'),
'capacity',(SELECT capacity FROM event_session WHERE id='$sid'),
'confirmed',(SELECT count(*) FROM booking WHERE session_id='$sid' AND status='CONFIRMED'),
'cancelled',(SELECT count(*) FROM booking WHERE session_id='$sid' AND status='CANCELLED'),
'accepted',(SELECT count(*) FROM offer WHERE session_id='$sid' AND status='ACCEPTED'),
'fulfilled',(SELECT count(*) FROM waitlist_entry WHERE session_id='$sid' AND status='FULFILLED'),
'checkins',(SELECT count(*) FROM check_in c JOIN pass p ON p.id=c.pass_id JOIN booking b ON b.id=p.booking_id WHERE b.session_id='$sid'),
'outbox_offer_created',(SELECT count(*) FROM notification_outbox n JOIN offer o ON n.aggregate_id=o.id WHERE o.session_id='$sid' AND n.kind='offer_created'),
'outbox_sent',(SELECT count(*) FROM notification_outbox n WHERE n.payload->>'session_id'='$sid' AND n.status='SENT'));
"@
        $database = (Compose exec -T postgres psql -U mesto -d mesto_demo -Atc $query | ConvertFrom-Json)
        if ($database.capacity -ne 1 -or $database.confirmed -ne 1 -or $database.cancelled -ne 1 -or $database.accepted -ne 1 -or $database.fulfilled -ne 1 -or $database.checkins -ne 1 -or $database.outbox_offer_created -ne 1 -or $database.outbox_sent -ne 0) { throw 'DB invariant mismatch' }
        $results += [ordered]@{run=$run; reset_seconds=$resetWatch.Elapsed.TotalSeconds; scenario_seconds=$watch.Elapsed.TotalSeconds; initial=$initial; completed=$completed; database=$database}
        Write-Output ("PASS: run $run; reset {0:F3}s; offline scenario {1:F3}s; DB final state verified" -f $resetWatch.Elapsed.TotalSeconds,$watch.Elapsed.TotalSeconds)
    }
    $results | ConvertTo-Json -Depth 8 | Set-Content -Encoding utf8 (Join-Path $PSScriptRoot 'repeat-demo.json')
    Compose exec -T backend python -m mesto_est.demo reset --organization 3f3f7aea-e160-576a-9a7c-8b2bcd59ba9b
    Compose exec -T backend python -m mesto_est.demo status
} finally {
    Compose down
}
