# deploy-praccrew.ps1 (2026-11-20): first deployment of PracCrew (pracSI\pracCrew), wired into PracHub and pracMCP, plus the
# first admin grant. Safe to re-run: an existing .env.docker, its keys and the database volume are kept; only missing keys are
# issued.
#   powershell -ExecutionPolicy Bypass -File D:\pracspherev3\deploy-praccrew.ps1
#   ... -DryRun (show what it would do)   -Yes (add PracAuth return addresses / pracMCP upstream without asking)
#   ... -NoStart (env + keys only)        -AdminEmail you@firm.in (default mail@db2.in)
#
#  1. Creates pracSI\pracCrew\.env.docker from docker.env.example with a new DB password and a new CREW_KEYS Fernet key; the
#     PracAuth tenant id is read from PracHub's service clients.
#  2. Wires PracCrew into PracHub (PracHub\backend\tools\wire_apps.py, keys on stdin only): HUB_SERVICE_KEY (app -> PracHub,
#     scopes events:write, parties:read) and the key PracHub uses to call PracCrew (SERVICE_KEYS caller prachub).
#  3. Adds crew.db2.in and the local addresses to PracAuth ALLOWED_RETURN_ORIGINS (asks unless -Yes; backs up the file).
#  4. Adds the praccrew upstream to pracMCP's UPSTREAMS (so agents see PracCrew's read-only tools) and restarts pracMCP's API
#     (asks unless -Yes; backs up the file).
#  5. Builds and starts the stack, checks /api/health, refreshes the PracHub launcher tiles (sync_apps.py).
#  6. Grants the first admin: PracAuth\scripts\govern.py grant <AdminEmail> praccrew admin.
# Copies of every .env.docker it changes go to D:\pracsphere-backups\_env (outside the repo). CREW_KEYS must stay backed up there.
param([switch]$DryRun, [switch]$SkipPracAuth, [switch]$SkipMcp, [switch]$Yes, [switch]$NoStart, [string]$AdminEmail = 'mail@db2.in')
$ErrorActionPreference = 'Stop'
$root = 'D:\pracspherev3'
$hubDir = Join-Path $root 'PracHub'
$appDir = Join-Path $root 'pracSI\pracCrew'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$envBackup = Join-Path 'D:\pracsphere-backups\_env' $stamp
New-Item -ItemType Directory -Force (Join-Path $root 'state') | Out-Null
try { Start-Transcript -Path (Join-Path $root "state\deploy-praccrew-$stamp.log") | Out-Null } catch { }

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
function Ask([string]$q) { if ($DryRun) { return 'n' } elseif ($Yes) { return 'y' } else { return (Read-Host $q) } }

$key = 'praccrew'; $web = 5310; $dev = 5311; $sub = 'crew'

# ---- shared values ----
function Invoke-Hub([string[]]$cmd) { Push-Location $hubDir; try { return (docker compose --env-file .env.docker @cmd) } finally { Pop-Location } }
$tenant = (Invoke-Hub @('exec', '-T', 'db', 'psql', '-U', 'prachub', '-d', 'prachub', '-At', '-c',
    'select tenant_id from service_clients where tenant_id is not null and active group by tenant_id order by count(*) desc limit 1') | Select-Object -First 1)
$tenant = "$tenant".Trim()
if ($tenant -notmatch '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$') {
    throw "Could not read the tenant id from PracHub (got '$tenant'). Is the PracHub stack running?"
}
Write-Host "Tenant: $tenant"

# ---- 1. load or create .env.docker ----
$path = Join-Path $appDir '.env.docker'
$changed = $false; $isNew = $false
if (Test-Path $path) { $m = Read-EnvFile $path }
else {
    $m = Read-EnvFile (Join-Path $appDir 'docker.env.example')
    foreach ($k in @($m.Keys)) { if ($m[$k] -match '<.*>') { $m[$k] = '' } }   # no placeholders left behind
    $m['PRACCREW_DB_PASSWORD'] = New-Password
    $m['PRACAUTH_TENANT_ID'] = $tenant
    $isNew = $true; $changed = $true
}
if (Is-Blank $m['CREW_KEYS']) { $m['CREW_KEYS'] = New-FernetKey; $changed = $true; Write-Host '  CREW_KEYS issued (back it up: it is copied to D:\pracsphere-backups\_env)' }
if (Is-Blank $m['PRACAUTH_TENANT_ID']) { $m['PRACAUTH_TENANT_ID'] = $tenant; $changed = $true }
if (-not $m.Contains('WORKOS_URL')) { $m['WORKOS_URL'] = 'http://pracworkos-api:8000'; $changed = $true }   # job picker (2026-11-20)
$hubKey = ''; $prachubKey = ''
if (Is-Blank $m['HUB_SERVICE_KEY']) { $hubKey = New-Token 'psk_'; $m['HUB_SERVICE_KEY'] = $hubKey; $changed = $true }
$entries = @(("$($m['SERVICE_KEYS'])" -split ';') | Where-Object { $_ -and $_ -notmatch '<' })
if (-not ($entries -match '^prachub:')) {
    $prachubKey = New-Token 'psk_'
    $entries += "prachub:$(Sha256Hex $prachubKey):events"
    $m['SERVICE_KEYS'] = ($entries -join ';'); $changed = $true
}
Write-Host ("  PracCrew  {0}" -f $(if ($isNew) { 'new .env.docker' } elseif ($changed) { 'keys added' } else { 'already configured' }))

# ---- 2. PracHub first, then the env file ----
if ($hubKey -or $prachubKey) {
    $wire = @([ordered]@{ app_key = $key; name = 'PracCrew'; tenant_id = $tenant; scopes = @('events:write', 'parties:read'); hub_key = $hubKey;
                          prachub_key = $prachubKey; governance = $false; api_url = "http://$key-api:8000" })
    Write-Host '== PracHub: service client' -ForegroundColor Cyan
    if ($DryRun) { Write-Host "  would wire $key" }
    else {
        $json = ConvertTo-Json -InputObject @($wire) -Depth 5 -Compress
        $py = "import json`nWIRE = json.loads(r'''$json''')`n" + (Get-Content -Raw (Join-Path $hubDir 'backend\tools\wire_apps.py'))
        Push-Location $hubDir
        $out = $py | docker compose --env-file .env.docker exec -T api python -
        $code = $LASTEXITCODE
        Pop-Location
        $out | ForEach-Object { Write-Host $_ }
        if ($code -ne 0 -or @($out -match '^\s*WIRED ').Count -ne 1) { throw 'PracHub wiring failed: no env file was written. Fix and re-run.' }
    }
}
if ($changed) {
    if ($DryRun) { Write-Host "  would write $path" }
    else {
        New-Item -ItemType Directory -Force $envBackup | Out-Null
        if (Test-Path $path) { Copy-Item $path (Join-Path $envBackup 'pracCrew.env.docker.before') }
        ($m.Keys | ForEach-Object { "$_=$($m[$_])" }) | Set-Content -Encoding ascii $path
        Copy-Item $path (Join-Path $envBackup 'pracCrew.env.docker')
        Write-Host "  .env.docker $(if ($isNew) { 'created' } else { 'updated' }) (copy in $envBackup)"
    }
}

# ---- 3. PracAuth sign-in return addresses ----
$authEnvPath = Join-Path $root 'PracAuth\.env.docker'
if (-not $SkipPracAuth -and (Test-Path $authEnvPath)) {
    $want = @("https://$sub.db2.in", "http://127.0.0.1:$web", "http://127.0.0.1:$dev")
    $lines = Get-Content $authEnvPath
    $idx = -1; for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^ALLOWED_RETURN_ORIGINS=') { $idx = $i; break } }
    if ($idx -lt 0) { Write-Host 'PracAuth .env.docker has no ALLOWED_RETURN_ORIGINS line; add the addresses by hand.' -ForegroundColor Yellow }
    else {
        $have = @($lines[$idx].Substring(23) -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
        $add = @($want | Where-Object { $have -notcontains $_ })
        if ($add.Count -eq 0) { Write-Host '== PracAuth: return addresses already listed' -ForegroundColor Cyan }
        else {
            Write-Host "== PracAuth: $($add.Count) sign-in return addresses to add:" -ForegroundColor Cyan; $add | ForEach-Object { "   $_" }
            if ((Ask 'Add them and restart PracAuth now? Sign-in blips for a few seconds (y/N)') -eq 'y') {
                New-Item -ItemType Directory -Force $envBackup | Out-Null; Copy-Item $authEnvPath (Join-Path $envBackup 'PracAuth.env.docker')
                $lines[$idx] = 'ALLOWED_RETURN_ORIGINS=' + (($have + $add) -join ',')
                $lines | Set-Content -Encoding ascii $authEnvPath
                Push-Location (Join-Path $root 'PracAuth'); docker compose --env-file .env.docker up -d; Pop-Location
                Write-Host '  PracAuth restarted with the new addresses.'
            } else { Write-Host '  Skipped: sign-in to PracCrew fails until PracAuth lists them.' -ForegroundColor Yellow }
        }
    }
}

# ---- 4. pracMCP upstream (PracCrew's read-only MCP tools) ----
$mcpDir = Join-Path $root 'pracSI\pracMCP'
$mcpEnv = Join-Path $mcpDir '.env.docker'
$entry = "praccrew|PracCrew|http://praccrew-api:8000/api/mcp"
if (-not $SkipMcp -and (Test-Path $mcpEnv)) {
    $lines = Get-Content $mcpEnv
    $idx = -1; for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^UPSTREAMS=') { $idx = $i; break } }
    if ($idx -ge 0 -and $lines[$idx] -notmatch '(^|[=;])praccrew\|') {
        Write-Host "== pracMCP: add upstream $entry" -ForegroundColor Cyan
        if ((Ask 'Add it and restart the pracMCP API now? Agents reconnect within seconds (y/N)') -eq 'y') {
            New-Item -ItemType Directory -Force $envBackup | Out-Null; Copy-Item $mcpEnv (Join-Path $envBackup 'pracMCP.env.docker')
            $lines[$idx] = $lines[$idx].TrimEnd(';') + ";$entry"
            $lines | Set-Content -Encoding ascii $mcpEnv
            Push-Location $mcpDir
            $ErrorActionPreference = 'Continue'; docker compose --env-file .env.docker up -d; $mcpCode = $LASTEXITCODE; $ErrorActionPreference = 'Stop'
            Pop-Location
            if ($mcpCode -eq 0) { Write-Host '  pracMCP (re)started with the PracCrew upstream.' }
            else { Write-Host "  pracMCP did not start (code $mcpCode). Try: cd $mcpDir; docker compose --env-file .env.docker down; docker compose --env-file .env.docker up -d" -ForegroundColor Yellow }
        } else { Write-Host '  Skipped: agents do not see PracCrew tools until it is added.' -ForegroundColor Yellow }
    } else { Write-Host '== pracMCP: PracCrew upstream already listed (or no UPSTREAMS line)' -ForegroundColor Cyan }
    try { $null = Invoke-RestMethod 'http://127.0.0.1:5330/api/health' -TimeoutSec 5; Write-Host '  pracMCP is up (the crew reaches tools and the model through it).' }
    catch { Write-Host '  pracMCP is NOT answering on 5330: crew members cannot work until it runs (PracDevOps, or docker compose up -d in pracSI\pracMCP).' -ForegroundColor Yellow }
}

# ---- 5. build, start, launcher tiles ----
if ($NoStart -or $DryRun) { Write-Host 'Not starting the stack (-NoStart / -DryRun).'; try { Stop-Transcript | Out-Null } catch { }; return }
docker network inspect pracsphere *> $null; if ($LASTEXITCODE -ne 0) { docker network create pracsphere | Out-Null }
Write-Host '== PracCrew : docker compose up -d --build' -ForegroundColor Cyan
Push-Location $appDir
$ErrorActionPreference = 'Continue'; docker compose --env-file .env.docker up -d --build; $code = $LASTEXITCODE; $ErrorActionPreference = 'Stop'
Pop-Location
if ($code -ne 0) { throw "docker compose failed ($code)" }
$health = 'not answering after 120 s'
for ($i = 0; $i -lt 24; $i++) {
    try { $h = Invoke-RestMethod "http://127.0.0.1:$web/api/health" -TimeoutSec 5; $health = "ok ($($h.status), db $($h.db))"; break } catch { Start-Sleep -Seconds 5 }
}
Write-Host "  health: $health"
Write-Host '== PracHub launcher tiles (sync_apps.py)' -ForegroundColor Cyan
Push-Location $hubDir
Get-Content -Raw backend\tools\sync_apps.py | docker compose --env-file .env.docker exec -T api python -
Pop-Location

# ---- 6. first admin grant ----
Write-Host "== PracAuth: grant $AdminEmail praccrew admin" -ForegroundColor Cyan
Push-Location (Join-Path $root 'PracAuth')
$ErrorActionPreference = 'Continue'
$py = if (Get-Command python -ErrorAction SilentlyContinue) { 'python' } else { 'py' }
& $py scripts\govern.py grant $AdminEmail praccrew admin
if ($LASTEXITCODE -ne 0) { Write-Host "  Grant failed (code $LASTEXITCODE); run it by hand: cd D:\pracspherev3\PracAuth; python scripts\govern.py grant $AdminEmail praccrew admin" -ForegroundColor Yellow }
$ErrorActionPreference = 'Stop'
Pop-Location
Write-Host ''
Write-Host 'Still to do by hand:' -ForegroundColor Cyan
Write-Host "  1. Cloudflare tunnel (Sai): $sub.db2.in -> http://127.0.0.1:$web"
Write-Host '  2. Grant a second manager (the reviewer): python PracAuth\scripts\govern.py grant <email> praccrew manager'
Write-Host '  3. Per crew member: PracMCP > Connections (local model, personal_sensitive, apps incl. pracai), sign in, paste the key (docs/runbook.md).'
Write-Host "DEPLOY-PRACCREW FINISHED ($health)"
try { Stop-Transcript | Out-Null } catch { }
