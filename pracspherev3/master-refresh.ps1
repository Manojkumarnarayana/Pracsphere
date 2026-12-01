# PracSphere master refresh: pulls the latest code and rebuilds/restarts every Docker stack on this machine.
#
#   powershell -ExecutionPolicy Bypass -File master-refresh.ps1                 # refresh stacks that are already running
#   powershell -ExecutionPolicy Bypass -File master-refresh.ps1 -DryRun         # show what would happen, change nothing
#   powershell -ExecutionPolicy Bypass -File master-refresh.ps1 -Only pracROC,PracHub
#   powershell -ExecutionPolicy Bypass -File master-refresh.ps1 -Skip Praclead
#   powershell -ExecutionPolicy Bypass -File master-refresh.ps1 -IncludeStopped # also start stacks that are currently down
#   powershell -ExecutionPolicy Bypass -File master-refresh.ps1 -Register       # schedule it weekly (Sunday 03:00)
#
# Per stack: (1) pg_dump of its Postgres container to D:\pracsphere-backups\<app>\, (2) docker compose up -d --build,
# (3) wait until every container is healthy. A failed stack is reported and the run carries on with the next one.
# Volumes are never removed. Stacks with no containers are skipped (they are started by hand) unless -IncludeStopped.
# Log: D:\pracsphere-backups\_refresh-logs\refresh-<timestamp>.log
param(
    [string[]]$Only,
    [string[]]$Skip,
    [switch]$IncludeStopped,
    [switch]$NoPull,
    [switch]$NoBackup,
    [switch]$NoPrune,
    [switch]$DryRun,
    [switch]$Register,
    [string]$BackupRoot = 'D:\pracsphere-backups',
    [int]$KeepBackups = 8,
    [int]$TimeoutSeconds = 300
)

$ErrorActionPreference = 'Continue'
$root = $PSScriptRoot
Set-Location $root

if ($Register) {
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$root\master-refresh.ps1`"" -WorkingDirectory $root
    $trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 3:00am
    Register-ScheduledTask -TaskName 'PracSphere weekly refresh' -Action $action -Trigger $trigger -RunLevel Highest -Force | Out-Null
    Write-Host 'Scheduled "PracSphere weekly refresh": every Sunday 03:00 (change it in Task Scheduler).'
    exit 0
}

# Order matters: PracAuth and Prac2FA first (they own the shared "pracsphere" network and sign-in), then the rest.
# Web = host port used for the final report only; Compose = non-default compose file; Env = env file passed to compose.
$stacks = @(
    @{ Name = 'PracAuth';         Web = $null }
    @{ Name = 'Prac2FA';          Web = 5601; Compose = 'docker-compose.stack.yml' }
    @{ Name = 'PracHub';          Web = 5930 }
    @{ Name = 'PracDevOps';       Web = 5940 }   # database + web only; its API runs on the host (see PracDevOps/README.md)
    @{ Name = 'pracROC';          Web = 5110 }
    @{ Name = 'pracworkos';       Web = 5210 }
    @{ Name = 'PracSupport';      Web = 5510 }
    @{ Name = 'PracGST';          Web = 5702 }
    @{ Name = 'PracTax';          Web = 5712 }
    @{ Name = 'PracVault';        Web = 5722 }
    @{ Name = 'PracAudit';        Web = 5732 }
    @{ Name = 'PracIPR';          Web = 5742 }
    @{ Name = 'PracTDS';          Web = 5752 }
    @{ Name = 'PracFEMA';         Web = 5762 }
    @{ Name = 'PracLicenses';     Web = 5772 }
    @{ Name = 'PracNGO';          Web = 5782 }
    @{ Name = 'PracTrade';        Web = 5792 }
    @{ Name = 'PracLabour';       Web = 5870 }
    @{ Name = 'PracIBC';          Web = 5880 }
    @{ Name = 'PracSEBI';         Web = 5890 }
    @{ Name = 'PracSIVault';   Web = 5340; Dir = 'pracSI\PracSIVault' }
    @{ Name = 'pracAiSync';       Web = 5320; Dir = 'pracSI\pracAiSync' }
    @{ Name = 'pracMCP';          Web = 5330; Dir = 'pracSI\pracMCP' }
    @{ Name = 'pracAI';           Web = 5360; Dir = 'pracSI\pracAI' }
    @{ Name = 'pracMDOCR';        Web = 5370; Dir = 'pracSI\pracMDOCR' }
    @{ Name = 'pracBrowser';      Web = 5380; Dir = 'pracSI\pracBrowser' }
    @{ Name = 'pracAgentChromeEX'; Web = 5390; Dir = 'pracSI\pracAgentChromeEX' }
    @{ Name = 'PracCrew';         Web = 5310; Dir = 'pracSI\pracCrew' }
    @{ Name = 'pracAgentLite';    Web = $null; Dir = 'pracSI\pracAgentLite' }   # host-network agent gateway + dashboard (127.0.0.1:9119); no web port
    @{ Name = 'Praclead';         Web = 5820 }
    @{ Name = 'praclegal';        Web = 5830 }
    @{ Name = 'PracHRMS';         Web = 5840 }
    @{ Name = 'PracClientPortal'; Web = 5850 }
    @{ Name = 'PracDraftDesk';    Web = 5860 }
    @{ Name = 'PracFrontDesk';    Web = 5952 }
    @{ Name = 'PracBills';        Web = 5962 }
    @{ Name = 'PracChat';         Web = 5972 }
    @{ Name = 'PracPayroll';      Web = 5982 }
    @{ Name = 'PracOffice';       Web = 5992 }
    @{ Name = 'PracBridge';       Web = 5452 }
    @{ Name = 'PracFinancials';   Web = 5462 }
    @{ Name = 'PracCMA';          Web = 5472 }
    @{ Name = 'PracAcademy';      Web = 5552 }
    @{ Name = 'PracExpenses';     Web = 5482 }
    @{ Name = 'PracTalent';       Web = 5562 }
    @{ Name = 'pracSphere';       Web = 5900 }
    @{ Name = 'pracIntern';       Web = 5901 }
    @{ Name = 'PracWebTools';     Web = 5920 }
)

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$logDir = Join-Path $BackupRoot '_refresh-logs'
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir "refresh-$stamp.log"
function Say([string]$m) { $line = "[$(Get-Date -Format 'HH:mm:ss')] $m"; Write-Host $line; Add-Content -Path $log -Value $line }

docker version --format '{{.Server.Version}}' 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) { Say 'Docker is not running. Start Docker Desktop and run again.'; exit 1 }

# 1. Latest code
if (-not $NoPull -and -not $DryRun) {
    $dirty = git status --porcelain --untracked-files=no
    if ($dirty) { Say 'Working tree has uncommitted changes: skipping git pull (deploying what is on disk).' }
    else {
        Say 'git pull --ff-only'
        git pull --ff-only 2>&1 | ForEach-Object { Say "  $_" }
        if ($LASTEXITCODE -ne 0) { Say 'git pull failed: deploying what is on disk.' }
    }
}
Say ('Commit: ' + (git log -1 --format='%h %s'))

# 2. Shared network
docker network inspect pracsphere 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Say 'Creating the shared "pracsphere" network'
    if (-not $DryRun) { docker network create pracsphere | Out-Null }
}

function Get-ComposeArgs($s, $dir) {
    $a = @()
    if ($s.Compose) { $a += @('-f', $s.Compose) }
    foreach ($f in '.env.docker') { if (Test-Path (Join-Path $dir $f)) { $a += @('--env-file', $f) } }
    return $a
}

# Waits until no container of the stack is starting/unhealthy/restarting. Returns $true when all are fine.
function Wait-Healthy($dir, $composeArgs, [int]$timeout) {
    $deadline = (Get-Date).AddSeconds($timeout)
    while ($true) {
        $bad = @(); $pending = $false
        $ids = docker compose @composeArgs ps -a -q 2>$null
        foreach ($id in $ids) {
            $i = (docker inspect $id --format '{{.Name}}|{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{end}}|{{.State.ExitCode}}') -split '\|'
            if ($i[1] -eq 'exited') { if ($i[3] -ne '0') { $bad += $i[0].TrimStart('/') }; continue }  # finished jobs (migrate) inherit the image HEALTHCHECK; ignore it
            if ($i[1] -eq 'restarting' -or $i[2] -eq 'unhealthy' -or ($i[1] -eq 'exited' -and $i[3] -ne '0')) { $bad += $i[0].TrimStart('/') }
            elseif ($i[2] -eq 'starting' -or $i[1] -eq 'created') { $pending = $true }
        }
        if (-not $pending) { return ,$bad }
        if ((Get-Date) -gt $deadline) { return ,($bad + 'timed out waiting for health checks') }
        Start-Sleep -Seconds 5
    }
}

$results = @()
:stack foreach ($s in $stacks) {
    $name = $s.Name
    if ($Only -and ($Only -notcontains $name)) { continue }
    if ($Skip -and ($Skip -contains $name)) { $results += [pscustomobject]@{ App = $name; Result = 'skipped (-Skip)' }; continue }
    $dir = Join-Path $root $(if ($s.Dir) { $s.Dir } else { $name })
    $composeFile = if ($s.Compose) { $s.Compose } else { 'docker-compose.yml' }
    if (-not (Test-Path (Join-Path $dir $composeFile))) { $results += [pscustomobject]@{ App = $name; Result = 'skipped (no compose file)' }; continue }

    Push-Location $dir
    try {
        $ca = Get-ComposeArgs $s $dir
        $existing = @(docker compose @ca ps -a -q 2>$null)
        if ($existing.Count -eq 0 -and -not $IncludeStopped -and $Only -notcontains $name) {
            Say "== $name : no containers (started by hand), skipped"
            $results += [pscustomobject]@{ App = $name; Result = 'skipped (not running)' }
            continue
        }
        Say "== $name"
        if ($DryRun) { Say "   would back up, then: docker compose $($ca -join ' ') up -d --build"; $results += [pscustomobject]@{ App = $name; Result = 'dry run' }; continue }

        # Backup every running Postgres service of the stack
        if (-not $NoBackup) {
            $services = @(docker compose @ca config --services 2>$null)
            foreach ($svc in ($services | Where-Object { $_ -match '^(postgres|db|database|pg)$' })) {
                if (-not (docker compose @ca ps -q $svc 2>$null)) { continue }
                $bdir = Join-Path $BackupRoot $name
                New-Item -ItemType Directory -Force $bdir | Out-Null
                $file = "$name-$svc-$stamp.dump"
                docker compose @ca exec -T $svc sh -c "pg_dump -U `"`$POSTGRES_USER`" -d `"`$POSTGRES_DB`" -Fc -f /tmp/$file"
                if ($LASTEXITCODE -ne 0) { Say "   BACKUP FAILED for ${svc} - stack not refreshed"; $results += [pscustomobject]@{ App = $name; Result = 'FAILED (backup)' }; continue stack }
                docker compose @ca cp "${svc}:/tmp/$file" (Join-Path $bdir $file) | Out-Null
                docker compose @ca exec -T $svc rm -f "/tmp/$file" | Out-Null
                Say "   backup: $bdir\$file"
                Get-ChildItem $bdir -Filter '*.dump' | Sort-Object LastWriteTime -Descending | Select-Object -Skip $KeepBackups | Remove-Item -Force
            }
        }

        docker compose @ca up -d --build 2>&1 | ForEach-Object { Add-Content -Path $log -Value "   $_" }
        if ($LASTEXITCODE -ne 0) {
            Say '   docker compose up FAILED (see log)'
            $results += [pscustomobject]@{ App = $name; Result = 'FAILED (up)' }; continue
        }
        $bad = Wait-Healthy $dir $ca $TimeoutSeconds
        if ($bad.Count -gt 0) {
            Say "   UNHEALTHY: $($bad -join ', ')"
            $results += [pscustomobject]@{ App = $name; Result = "FAILED (health: $($bad -join ', '))" }
        } else {
            $results += [pscustomobject]@{ App = $name; Result = $(if ($s.Web) { "ok (port $($s.Web))" } else { 'ok' }) }
        }
    } finally { Pop-Location }
}

if (-not $NoPrune -and -not $DryRun) {
    Say 'Pruning dangling images (named images, volumes and networks are kept)'
    docker image prune -f | Out-Null
}

if (-not $DryRun) {
    Say 'Refreshing PracHub launcher tiles from every app manifest'
    try { & (Join-Path $root 'sync-hub-apps.ps1') 2>&1 | ForEach-Object { Add-Content -Path $log -Value "   $_" } } catch { Say "   hub sync failed: $_" }
}

Say '---- Summary ----'
$results | Format-Table -AutoSize | Out-String | ForEach-Object { Say $_ }
Say "Log: $log"
if ($results | Where-Object { $_.Result -like 'FAILED*' }) { exit 1 }
