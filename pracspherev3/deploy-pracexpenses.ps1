# deploy-pracexpenses.ps1 (2026-11-16): first deployment of PracExpenses, wired into PracHub, plus the first admin grant.
#   powershell -ExecutionPolicy Bypass -File D:\pracspherev3\deploy-pracexpenses.ps1
#   ... -DryRun (show what it would do)   -Yes (add PracAuth return addresses without asking)   -NoStart (env + keys only)
#   ... -AdminEmail you@firm.in (default mail@db2.in)
#
# Same steps as deploy-gap1-apps.ps1, for PracExpenses only. Safe to re-run: an existing .env.docker, its keys and the database
# volume are kept; only missing keys are issued.
#  1. Creates PracExpenses\.env.docker from docker.env.example with a new DB password; the PracAuth tenant id is read from
#     PracHub's service clients.
#  2. Wires PracExpenses into PracHub (PracHub\backend\tools\wire_apps.py, keys on stdin only): HUB_SERVICE_KEY (app -> PracHub,
#     scopes events:write, parties:read) and the key PracHub uses to call PracExpenses (SERVICE_KEYS caller prachub).
#  3. Adds expenses.db2.in and the local addresses to PracAuth ALLOWED_RETURN_ORIGINS (asks unless -Yes; backs up the file).
#  4. Builds and starts the stack, checks /api/health, refreshes the PracHub launcher tiles (sync_apps.py).
#  5. Grants the first admin: PracAuth\scripts\govern.py grant <AdminEmail> pracexpenses admin.
# Copies of every .env.docker it changes go to D:\pracsphere-backups\_env (outside the repo).
param([string[]]$Only, [switch]$DryRun, [switch]$SkipPracAuth, [switch]$Yes, [switch]$NoStart, [string]$AdminEmail = 'mail@db2.in')
$ErrorActionPreference = 'Stop'
$root = 'D:\pracspherev3'
$hubDir = Join-Path $root 'PracHub'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$envBackup = Join-Path 'D:\pracsphere-backups\_env' $stamp
New-Item -ItemType Directory -Force (Join-Path $root 'state') | Out-Null
try { Start-Transcript -Path (Join-Path $root "state\deploy-pracexpenses-$stamp.log") | Out-Null } catch { }

function New-Secret([int]$n = 32) { $b = New-Object byte[] $n; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); return $b }
function New-FernetKey { return ([Convert]::ToBase64String((New-Secret 32))).Replace('+', '-').Replace('/', '_') }
function New-Token([string]$prefix = '') { return $prefix + ([Convert]::ToBase64String((New-Secret 32))).Replace('+', '-').Replace('/', '_').TrimEnd('=') }
function New-Password { return ([Convert]::ToBase64String((New-Secret 24))).Replace('+', 'A').Replace('/', 'B').Replace('=', '') }
function Sha256Hex([string]$s) { $h = [Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($s)); return -join ($h | ForEach-Object { $_.ToString('x2') }) }
function Read-EnvFile([string]$path) {
    $map = [ordered]@{}
    foreach ($l in (Get-Content $path)) {
        if ($l -match '^\s*#' -or $l -notmatch '=') { continue }
        $i = $l.IndexOf('='); $map[$l.Substring(0, $i).Trim()] = $l.Substring($i + 1)
    }
    return $map
}
function Is-Blank($v) { return ([string]::IsNullOrWhiteSpace($v) -or $v -match '<.*>' -or $v -eq 'change-me' -or $v -eq 'CHANGE_ME') }

# ---- the app (scopes: what PracExpenses calls on PracHub: activity events and the party search) ----
$apps = [ordered]@{
    'PracExpenses' = @{ Key = 'pracexpenses'; Web = 5482; Dev = 5481; Sub = 'expenses'; Db = 'PRACEXPENSES_DB_PASSWORD'; Gov = $false
                   Scopes = @('events:write', 'parties:read') }
}
if ($Only) { $Only = @($Only | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ }) }
$targets = if ($Only) { @($apps.Keys | Where-Object { $Only -contains $_ }) } else { @($apps.Keys) }
if ($Only -and $targets.Count -ne $Only.Count) { throw "Unknown app in -Only. Known: $($apps.Keys -join ', ')" }

# ---- shared values ----
function Invoke-Hub([string[]]$cmd) { Push-Location $hubDir; try { return (docker compose --env-file .env.docker @cmd) } finally { Pop-Location } }
$tenant = (Invoke-Hub @('exec', '-T', 'db', 'psql', '-U', 'prachub', '-d', 'prachub', '-At', '-c',
    'select tenant_id from service_clients where tenant_id is not null and active group by tenant_id order by count(*) desc limit 1') | Select-Object -First 1)
$tenant = "$tenant".Trim()
if ($tenant -notmatch '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$') {
    throw "Could not read the tenant id from PracHub (got '$tenant'). Is the PracHub stack running?"
}
Write-Host "Tenant: $tenant"

# ---- 1. load or create each .env.docker; decide which keys to issue ----
$envs = @{}; $isNew = @{}; $changed = @{}; $wire = @()
foreach ($name in $targets) {
    $a = $apps[$name]; $dir = Join-Path $root $name; $path = Join-Path $dir '.env.docker'
    if (Test-Path $path) { $m = Read-EnvFile $path; $isNew[$name] = $false }
    else {
        $m = Read-EnvFile (Join-Path $dir 'docker.env.example')
        $m[$a.Db] = New-Password
        $m['PRACAUTH_TENANT_ID'] = $tenant
        if ($m.Contains('PII_KEY')) { $m['PII_KEY'] = New-FernetKey }
        if ($m.Contains('PRACLEGAL_WEB_URL')) { $m['PRACLEGAL_WEB_URL'] = 'https://legal.db2.in' }
        $m['SERVICE_KEYS'] = ''
        $m['HUB_SERVICE_KEY'] = ''
        foreach ($k in @($m.Keys)) { if ($m[$k] -match '<.*>') { $m[$k] = '' } }   # no placeholders left behind
        $isNew[$name] = $true; $changed[$name] = $true
    }
    $hubKey = ''; $prachubKey = ''
    if (Is-Blank $m['HUB_SERVICE_KEY']) { $hubKey = New-Token 'psk_'; $m['HUB_SERVICE_KEY'] = $hubKey; $changed[$name] = $true }
    $entries = @(("$($m['SERVICE_KEYS'])" -split ';') | Where-Object { $_ -and $_ -notmatch '<' })
    if (-not ($entries -match '^prachub:')) {
        $prachubKey = New-Token 'psk_'
        $scope = if ($a.Gov) { 'events|governance' } else { 'events' }
        $entries += "prachub:$(Sha256Hex $prachubKey):$scope"
        $m['SERVICE_KEYS'] = ($entries -join ';'); $changed[$name] = $true
    }
    $envs[$name] = $m
    if ($hubKey -or $prachubKey) {
        $wire += [ordered]@{ app_key = $a.Key; name = $name; tenant_id = $tenant; scopes = $a.Scopes; hub_key = $hubKey;
                             prachub_key = $prachubKey; governance = $a.Gov; api_url = "http://$($a.Key)-api:8000" }
    }
    $what = @(); if ($isNew[$name]) { $what += 'new .env.docker' }; if ($hubKey) { $what += 'HUB_SERVICE_KEY' }; if ($prachubKey) { $what += 'prachub key' }
    Write-Host ("  {0,-11} {1}" -f $name, $(if ($what) { $what -join ', ' } else { 'already configured' }))
}

# ---- 2. PracHub first, then the env files ----
if ($wire.Count -gt 0) {
    Write-Host '== PracHub: service clients, party webhooks, governance keys' -ForegroundColor Cyan
    if ($DryRun) { $wire | ForEach-Object { Write-Host "  would wire $($_.app_key): $($_.scopes -join ',')" } }
    else {
        $json = ConvertTo-Json -InputObject @($wire) -Depth 5 -Compress
        $py = "import json`nWIRE = json.loads(r'''$json''')`n" + (Get-Content -Raw (Join-Path $hubDir 'backend\tools\wire_apps.py'))
        Push-Location $hubDir
        $out = $py | docker compose --env-file .env.docker exec -T api python -
        $code = $LASTEXITCODE
        Pop-Location
        $out | ForEach-Object { Write-Host $_ }
        if ($code -ne 0 -or @($out -match '^\s*WIRED ').Count -ne $wire.Count) { throw 'PracHub wiring failed: no env file was written. Fix and re-run.' }
    }
}
foreach ($name in $targets) {
    if (-not $changed[$name]) { continue }
    $path = Join-Path (Join-Path $root $name) '.env.docker'
    if ($DryRun) { Write-Host "  would write $path"; continue }
    if (Test-Path $path) { New-Item -ItemType Directory -Force $envBackup | Out-Null; Copy-Item $path (Join-Path $envBackup "$name.env.docker") }
    ($envs[$name].Keys | ForEach-Object { "$_=$($envs[$name][$_])" }) | Set-Content -Encoding ascii $path
    Write-Host "  $name .env.docker $(if ($isNew[$name]) { 'created' } else { 'updated (keys)' })"
}

# ---- 3. PracAuth sign-in return addresses ----
$authEnvPath = Join-Path $root 'PracAuth\.env.docker'
if (-not $SkipPracAuth -and (Test-Path $authEnvPath)) {
    $want = @(); foreach ($n in $targets) { $a = $apps[$n]; $want += "https://$($a.Sub).db2.in", "http://127.0.0.1:$($a.Web)", "http://127.0.0.1:$($a.Dev)" }
    $lines = Get-Content $authEnvPath
    $idx = -1; for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^ALLOWED_RETURN_ORIGINS=') { $idx = $i; break } }
    if ($idx -lt 0) { Write-Host 'PracAuth .env.docker has no ALLOWED_RETURN_ORIGINS line; add the addresses by hand.' -ForegroundColor Yellow }
    else {
        $have = @($lines[$idx].Substring(23) -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
        $add = @($want | Where-Object { $have -notcontains $_ })
        if ($add.Count -eq 0) { Write-Host '== PracAuth: return addresses already listed' -ForegroundColor Cyan }
        else {
            Write-Host "== PracAuth: $($add.Count) sign-in return addresses to add:" -ForegroundColor Cyan; $add | ForEach-Object { "   $_" }
            $ok = if ($DryRun) { 'n' } elseif ($Yes) { 'y' } else { Read-Host 'Add them and restart PracAuth now? Sign-in blips for a few seconds (y/N)' }
            if ($ok -eq 'y') {
                New-Item -ItemType Directory -Force $envBackup | Out-Null; Copy-Item $authEnvPath (Join-Path $envBackup 'PracAuth.env.docker')
                $lines[$idx] = 'ALLOWED_RETURN_ORIGINS=' + (($have + $add) -join ',')
                $lines | Set-Content -Encoding ascii $authEnvPath
                Push-Location (Join-Path $root 'PracAuth'); docker compose --env-file .env.docker up -d; Pop-Location
                Write-Host '  PracAuth restarted with the new addresses.'
            } else { Write-Host '  Skipped: sign-in to these apps fails until PracAuth lists them.' -ForegroundColor Yellow }
        }
    }
}

# ---- 4. build, start, launcher tiles ----
if ($NoStart -or $DryRun) { Write-Host 'Not starting the stacks (-NoStart / -DryRun).'; try { Stop-Transcript | Out-Null } catch { }; return }
docker network inspect pracsphere *> $null; if ($LASTEXITCODE -ne 0) { docker network create pracsphere | Out-Null }
$results = @()
foreach ($name in $targets) {
    $a = $apps[$name]
    Write-Host "== $name : docker compose up -d --build" -ForegroundColor Cyan
    Push-Location (Join-Path $root $name)
    $ErrorActionPreference = 'Continue'; docker compose --env-file .env.docker up -d --build; $code = $LASTEXITCODE; $ErrorActionPreference = 'Stop'
    Pop-Location
    if ($code -ne 0) { $results += [pscustomobject]@{ App = $name; Web = $a.Web; Health = "compose failed ($code)" }; continue }
    $health = 'not answering after 120 s'
    for ($i = 0; $i -lt 24; $i++) {
        try { $h = Invoke-RestMethod "http://127.0.0.1:$($a.Web)/api/health" -TimeoutSec 5; $health = "ok ($($h.status))"; break } catch { Start-Sleep -Seconds 5 }
    }
    $results += [pscustomobject]@{ App = $name; Web = $a.Web; Health = $health }
}
Write-Host '== PracHub launcher tiles (sync_apps.py)' -ForegroundColor Cyan
Push-Location $hubDir
Get-Content -Raw backend\tools\sync_apps.py | docker compose --env-file .env.docker exec -T api python -
Pop-Location
Write-Host ''
$results | Format-Table -AutoSize | Out-String -Width 200 | Write-Host
# ---- 5. first admin grant ----
Write-Host "== PracAuth: grant $AdminEmail pracexpenses admin" -ForegroundColor Cyan
Push-Location (Join-Path $root 'PracAuth')
$ErrorActionPreference = 'Continue'
$py = if (Get-Command python -ErrorAction SilentlyContinue) { 'python' } else { 'py' }
& $py scripts\govern.py grant $AdminEmail pracexpenses admin
if ($LASTEXITCODE -ne 0) { Write-Host "  Grant failed (code $LASTEXITCODE); run it by hand: cd D:\pracspherev3\PracAuth; python scripts\govern.py grant $AdminEmail pracexpenses admin" -ForegroundColor Yellow }
$ErrorActionPreference = 'Stop'
Pop-Location
Write-Host ''
Write-Host 'Still to do by hand:' -ForegroundColor Cyan
Write-Host '  1. Cloudflare tunnel (Sai): expenses.db2.in -> http://127.0.0.1:5482 (added 2026-11-16)'
Write-Host '  2. PracDevOps lists the new stack after its API restarts (git pull updated stacks.py).'
Write-Host 'DEPLOY-PRACEXPENSES FINISHED'
try { Stop-Transcript | Out-Null } catch { }
