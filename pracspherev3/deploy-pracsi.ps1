# deploy-pracsi.ps1 (2026-11-03): first deployment of the pracSI apps that have a Docker stack, wired to each other.
#   powershell -ExecutionPolicy Bypass -File D:\pracspherev3\deploy-pracsi.ps1
#   powershell -ExecutionPolicy Bypass -File D:\pracspherev3\deploy-pracsi.ps1 -Only pracAI,pracMDOCR
#   powershell -ExecutionPolicy Bypass -File D:\pracspherev3\deploy-pracsi.ps1 -DryRun     (show what it would do)
#   ... -Yes   answers yes to the PracAuth question (unattended run); output also goes to state\deploy-pracsi-<time>.log
#
# Apps: PracSIVault, pracAgentChromeEX, pracAI, pracMDOCR, pracBrowser, pracAiSync (pracMCP is already running; pracMEM
# and PracAgent Lite have no Docker stack). Safe to re-run: an existing .env.docker and every database volume are kept.
#
# What it does:
#  1. Creates each missing .env.docker from docker.env.example with new secrets (DB password, encryption keys). The
#     PracAuth tenant id is copied from pracMCP's .env.docker; PRACAUTH_ADMIN_KEY from PracAuth's ADMIN_API_KEY.
#  2. Wires the service keys between the apps itself (PracSIVault -> pracAI, pracMDOCR, pracBrowser, pracAgentChromeEX,
#     pracAiSync; pracAgentChromeEX playbooks -> pracBrowser). Only the PracAgent Lite key is written out, to
#     pracSI\PracSIVault\service-keys-ONCE.txt (git-ignored): paste it into PracAgent Lite, then delete the file.
#  3. Adds the apps' sign-in return addresses to PracAuth ALLOWED_RETURN_ORIGINS (asks first; backs up the file).
#  4. Builds and starts each stack, then checks /api/health on its web port.
# Copies of every .env.docker it changes go to D:\pracsphere-backups\_env (outside the repo).
param([string[]]$Only, [switch]$DryRun, [switch]$SkipPracAuth, [switch]$Yes)
$ErrorActionPreference = 'Stop'
$root = 'D:\pracspherev3'
$si = Join-Path $root 'pracSI'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$envBackup = Join-Path 'D:\pracsphere-backups\_env' $stamp
New-Item -ItemType Directory -Force (Join-Path $root 'state') | Out-Null
try { Start-Transcript -Path (Join-Path $root "state\deploy-pracsi-$stamp.log") | Out-Null } catch { }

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

# ---- the apps (order = start order: PracSIVault first, the others call it) ----
$apps = [ordered]@{
    'PracSIVault'       = @{ Dir = 'PracSIVault';       Web = 5340; Dev = 5341; Sub = 'sivault'; Db = 'PRACSIVAULT_DB_PASSWORD' }
    'pracAgentChromeEX' = @{ Dir = 'pracAgentChromeEX'; Web = 5390; Dev = 5391; Sub = 'agent';   Db = 'PRACAGENT_DB_PASSWORD' }
    'pracAI'            = @{ Dir = 'pracAI';            Web = 5360; Dev = 5361; Sub = 'ai';      Db = 'PRACAI_DB_PASSWORD' }
    'pracMDOCR'         = @{ Dir = 'pracMDOCR';         Web = 5370; Dev = 5371; Sub = 'ocr';     Db = 'PRACMDOCR_DB_PASSWORD' }
    'pracBrowser'       = @{ Dir = 'pracBrowser';       Web = 5380; Dev = 5381; Sub = 'browser'; Db = 'PRACBROWSER_DB_PASSWORD' }
    'pracAiSync'        = @{ Dir = 'pracAiSync';        Web = 5320; Dev = 5321; Sub = 'aisync';  Db = 'POSTGRES_PASSWORD' }
}
# powershell -File passes "-Only a,b" as one string: split it so both forms work
if ($Only) { $Only = @($Only | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ }) }
$targets = if ($Only) { @($apps.Keys | Where-Object { $Only -contains $_ }) } else { @($apps.Keys) }
if ($Only -and $targets.Count -ne $Only.Count) { throw "Unknown app in -Only. Known: $($apps.Keys -join ', ')" }

# ---- shared values ----
$tenant = ''
$mcpEnv = Join-Path $si 'pracMCP\.env.docker'
if (Test-Path $mcpEnv) { $t = (Read-EnvFile $mcpEnv)['PRACAUTH_TENANT_ID']; if (-not (Is-Blank $t)) { $tenant = $t } }
if (-not $tenant) { $tenant = Read-Host 'PracAuth tenant id (uuid) for PRACAUTH_TENANT_ID' }
# A pasted "PRACAUTH_TENANT_ID=<uuid>" once ended up as the value and was copied into every new app, which then
# refused every sign-in ("token belongs to another tenant" -> sso_error=exchange). Strip it and insist on a uuid.
$tenant = ($tenant -replace '^(PRACAUTH_TENANT_ID=)+', '').Trim()
if ($tenant -notmatch '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$') {
    throw "PRACAUTH_TENANT_ID '$tenant' is not a uuid. Fix it in pracSI\pracMCP\.env.docker first."
}
$authEnvPath = Join-Path $root 'PracAuth\.env.docker'
$adminKey = ''
if (Test-Path $authEnvPath) { $adminKey = (Read-EnvFile $authEnvPath)['ADMIN_API_KEY'] }
if (Is-Blank $adminKey) { Write-Host 'PracAuth ADMIN_API_KEY not found: PRACAUTH_ADMIN_KEY left empty (sign-in re-checks will refuse long-lived keys).' -ForegroundColor Yellow; $adminKey = '' }

# ---- 1. load or create every .env.docker (all of them, so keys can be wired even with -Only) ----
$envs = @{}; $isNew = @{}; $changed = @{}
foreach ($name in $apps.Keys) {
    $a = $apps[$name]; $dir = Join-Path $si $a.Dir; $path = Join-Path $dir '.env.docker'
    if (Test-Path $path) { $envs[$name] = Read-EnvFile $path; $isNew[$name] = $false; continue }
    $m = Read-EnvFile (Join-Path $dir 'docker.env.example')
    $m[$a.Db] = New-Password
    $m['PRACAUTH_TENANT_ID'] = $tenant
    if ($m.Contains('PRACAUTH_ADMIN_KEY')) { $m['PRACAUTH_ADMIN_KEY'] = $adminKey }
    $m['SERVICE_KEYS'] = ''
    $m['HUB_SERVICE_KEY'] = ''   # set after registering the app in PracHub
    switch ($name) {
        'PracSIVault' { $m['VAULT_KEYS'] = New-FernetKey }
        'pracAI' {
            $m['PII_VAULT_KEYS'] = New-FernetKey; $m['PII_FINGERPRINT_KEY'] = New-Token
            $m['SIVAULT_URL'] = 'http://pracsivault-api:8000'; $m['LLM_FAKE_ENABLED'] = 'false'
        }
        'pracMDOCR' { $m['STORAGE_KEYS'] = New-FernetKey; $m['WEBHOOK_KEYS'] = ''; $m['SIVAULT_URL'] = 'http://pracsivault-api:8000' }
        'pracBrowser' {
            $m['SESSION_KEYS'] = New-FernetKey; $m['STORAGE_KEYS'] = New-FernetKey; $m['WORKER_INTERNAL_KEY'] = New-Token
            $m['WEBHOOK_KEYS'] = ''; $m['PRACAI_URL'] = ''; $m['PRACAI_SERVICE_KEY'] = ''   # pracAI has no vault; PracSIVault does
            $m['SIVAULT_URL'] = 'http://pracsivault-api:8000'
        }
        'pracAgentChromeEX' {
            $m['CORS_ORIGINS'] = 'https://agent.db2.in'   # add ,chrome-extension://<id> once the extension id is known
            $m['SIVAULT_URL'] = 'http://pracsivault-api:8000'
        }
        'pracAiSync' { $m['RELAY_KEYS'] = New-FernetKey; $m['VAULT_URL'] = 'http://pracsivault-api:8000' }
    }
    foreach ($k in @($m.Keys)) { if ($m[$k] -match '<.*>') { $m[$k] = '' } }   # no placeholders left behind
    $envs[$name] = $m; $isNew[$name] = $true; $changed[$name] = $true
}

# ---- 2. service keys between the apps ----
function Grant-Key([string]$provider, [string]$caller, [string]$scope) {
    $plain = New-Token 'psk_'
    $entries = @(($envs[$provider]['SERVICE_KEYS'] -split ';') | Where-Object { $_ -and $_ -notmatch '<' -and -not $_.StartsWith("${caller}:") })
    $entries += "${caller}:$(Sha256Hex $plain):$scope"
    $envs[$provider]['SERVICE_KEYS'] = ($entries -join ';')
    $script:changed[$provider] = $true
    return $plain
}
function Wire([string]$consumer, [string]$var, [string]$provider, [string]$caller, [string]$scope) {
    if (-not (Is-Blank $envs[$consumer][$var])) { return }
    $envs[$consumer][$var] = Grant-Key $provider $caller $scope
    $script:changed[$consumer] = $true
    Write-Host "  key: $provider -> $consumer ($scope)"
}
Write-Host '== Service keys' -ForegroundColor Cyan
Wire 'pracAI'            'SIVAULT_SERVICE_KEY'   'PracSIVault'       'pracai'            'vault'
Wire 'pracMDOCR'         'SIVAULT_SERVICE_KEY'   'PracSIVault'       'pracmdocr'         'vault'
Wire 'pracBrowser'       'SIVAULT_SERVICE_KEY'   'PracSIVault'       'pracbrowser'       'redeem|vault|fill'
Wire 'pracAgentChromeEX' 'SIVAULT_SERVICE_KEY'   'PracSIVault'       'pracagentchromeex' 'redeem|vault'
Wire 'pracAiSync'        'VAULT_SERVICE_KEY'     'PracSIVault'       'pracaisync'        'agent'
Wire 'pracBrowser'       'PLAYBOOKS_SERVICE_KEY' 'pracAgentChromeEX' 'pracbrowser'       'playbooks'
# Scopes added after a key was issued reach the existing key too: only PracSIVault's hash entry is rewritten, the key
# the caller holds stays the same. 2026-11-05: pracBrowser gets `fill` (desktop "Fill sign-in from vault").
function Ensure-Scope([string]$provider, [string]$caller, [string]$scope) {
    $entries = @(($envs[$provider]['SERVICE_KEYS'] -split ';') | Where-Object { $_ })
    $out = @(foreach ($e in $entries) {
        $b = $e -split ':'
        if ($b.Count -eq 3 -and $b[0] -eq $caller -and $b[2] -ne $scope) {
            $script:changed[$provider] = $true; Write-Host "  scope: $provider -> $caller now $scope"; "$($b[0]):$($b[1]):$scope"
        } else { $e }
    })
    $envs[$provider]['SERVICE_KEYS'] = ($out -join ';')
}
Ensure-Scope 'PracSIVault' 'pracbrowser' 'redeem|vault|fill'
$onceFile = Join-Path $si 'PracSIVault\service-keys-ONCE.txt'
if (-not (@($envs['PracSIVault']['SERVICE_KEYS'] -split ';') -match '^pracagentlite:')) {
    $k = Grant-Key 'PracSIVault' 'pracagentlite' 'agent'
    $once = @("PracSIVault key for PracAgent Lite, created $(Get-Date -Format s).",
        'Put it in the PracAgent Lite profile .env as PRACSIVAULT_AGENT_KEY (see plugins\pracsphere-vault\README), then DELETE this file.', '', $k)
    if (-not $DryRun) { $once | Set-Content -Encoding ascii $onceFile }
    Write-Host '  key: PracSIVault -> PracAgent Lite (agent), written to service-keys-ONCE.txt'
}

# ---- write the env files ----
foreach ($name in $apps.Keys) {
    if (-not $changed[$name]) { continue }
    $path = Join-Path (Join-Path $si $apps[$name].Dir) '.env.docker'
    $what = if ($isNew[$name]) { 'created' } else { 'updated (service keys)' }
    if ($DryRun) { Write-Host "  would write $path ($what)"; continue }
    if (Test-Path $path) { New-Item -ItemType Directory -Force $envBackup | Out-Null; Copy-Item $path (Join-Path $envBackup "$name.env.docker") }
    ($envs[$name].Keys | ForEach-Object { "$_=$($envs[$name][$_])" }) | Set-Content -Encoding ascii $path
    Write-Host "  $name .env.docker $what"
}
if ($isNew['PracSIVault'] -and -not $DryRun) { Write-Host 'BACK UP the VAULT_KEYS line of pracSI\PracSIVault\.env.docker to your password manager now.' -ForegroundColor Yellow }

# ---- 3. PracAuth sign-in return addresses ----
if (-not $SkipPracAuth -and (Test-Path $authEnvPath)) {
    $want = @()
    foreach ($a in $apps.Values) { $want += "https://$($a.Sub).db2.in", "http://127.0.0.1:$($a.Web)", "http://127.0.0.1:$($a.Dev)" }
    $want += 'https://mcp.db2.in', 'http://127.0.0.1:5330', 'http://127.0.0.1:5331'   # pracMCP was missing too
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

# ---- 4. build and start ----
docker network inspect pracsphere *> $null; if ($LASTEXITCODE -ne 0) { if (-not $DryRun) { docker network create pracsphere | Out-Null } }
$start = @($apps.Keys | Where-Object { $targets -contains $_ -or ($changed[$_] -and -not $isNew[$_]) })   # + running providers whose keys changed
$results = @()
foreach ($name in $start) {
    $a = $apps[$name]; $dir = Join-Path $si $a.Dir
    $composeArgs = @('compose', '--env-file', '.env.docker')
    if ($name -eq 'pracAI') {
        $model = $envs['pracAI']['PRACAI_LLM_MODEL']; if (Is-Blank $model) { $model = 'qwen2.5-7b-instruct-q4_k_m.gguf' }
        if (Test-Path (Join-Path $dir "models\$model")) { $composeArgs += @('--profile', 'llm') }
        else { Write-Host "  pracAI: no models\$model yet, starting without the local model server." -ForegroundColor Yellow }
    }
    $composeArgs += @('up', '-d', '--build')
    Write-Host "== $name : docker $($composeArgs -join ' ')" -ForegroundColor Cyan
    if ($DryRun) { $results += [pscustomobject]@{ App = $name; Web = $a.Web; Health = 'dry run' }; continue }
    Push-Location $dir
    docker @composeArgs
    $code = $LASTEXITCODE
    Pop-Location
    if ($code -ne 0) { $results += [pscustomobject]@{ App = $name; Web = $a.Web; Health = "compose failed ($code)" }; continue }
    $health = 'not answering after 120 s'
    for ($i = 0; $i -lt 24; $i++) {
        try { $h = Invoke-RestMethod "http://127.0.0.1:$($a.Web)/api/health" -TimeoutSec 5; $health = "ok ($($h.status))"; break } catch { Start-Sleep -Seconds 5 }
    }
    $results += [pscustomobject]@{ App = $name; Web = $a.Web; Health = $health }
}
Write-Host ''
$results | Format-Table -AutoSize | Out-String -Width 200 | Write-Host

Write-Host 'Still to do by hand:' -ForegroundColor Cyan
Write-Host '  1. Cloudflare tunnel: route sivault/agent/ai/ocr/browser/aisync.db2.in to http://127.0.0.1:5340/5390/5360/5370/5380/5320'
Write-Host '  2. Access:  cd D:\pracspherev3\PracAuth; python scripts\govern.py grant you@firm.in <app_key> admin'
Write-Host '       app keys: pracsivault pracagent pracai pracmdocr pracbrowser pracaisync'
Write-Host '  3. PracHub > Admin > Register app, manifest http://<alias>:8000/api/manifest (pracsivault-api, pracagent-api, pracai-api,'
Write-Host '       pracmdocr-api, pracbrowser-api, pracaisync-api); put each key PracHub issues in that app''s HUB_SERVICE_KEY'
if (Test-Path $onceFile) { Write-Host '  4. PracAgent Lite key: pracSI\PracSIVault\service-keys-ONCE.txt -> paste, then delete the file' }
Write-Host '  5. pracAI local model: put the GGUF file in pracSI\pracAI\models\ and re-run with -Only pracAI'
Write-Host '  6. pracAgentChromeEX: add chrome-extension://<id> to CORS_ORIGINS and PracROC client id/secret when ready'
Write-Host 'DEPLOY-PRACSI FINISHED'
try { Stop-Transcript | Out-Null } catch { }
