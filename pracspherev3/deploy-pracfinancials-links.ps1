# deploy-pracfinancials-links.ps1 (2026-11-16): connect PracFinancials to the apps it reads from and files into (contract 27).
#   powershell -ExecutionPolicy Bypass -File D:\pracspherev3\deploy-pracfinancials-links.ps1
#   ... -DryRun (show what it would do)   -NoStart (keys and env only, no rebuild)
#
# Safe to re-run: a key already in place on both sides is kept; only a missing or one-sided key is issued again.
#  1. Issues the service keys PracFinancials needs, each with one scope, and writes the raw key in the caller's env file
#     and only its sha256 in the provider's SERVICE_KEYS:
#       PracFinancials -> PracVault (documents), PracBridge (records), PracBills (books), PracGST (returns),
#                         PracTax (ais), pracROC (companies)
#       PracTax -> PracFinancials (books)   pracROC -> PracFinancials (statements)   PracHub -> PracFinancials (events)
#  2. PracHub: points the party webhook at PracFinancials (wire_apps.py, keys on stdin only) and adds engagements:read and
#     engagements:write to PracFinancials's existing PracHub key (working files linked under engagements, contract 10).
#  3. Rebuilds the seven stacks through master-refresh.ps1 (database backup first; PracFinancials runs migration 0003).
# Prints no keys. Copies of every env file it changes go to D:\pracsphere-backups\_env (outside the repo).
param([switch]$DryRun, [switch]$NoStart)
$ErrorActionPreference = 'Stop'
$root = 'D:\pracspherev3'
$hubDir = Join-Path $root 'PracHub'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$envBackup = Join-Path 'D:\pracsphere-backups\_env' $stamp
New-Item -ItemType Directory -Force (Join-Path $root 'logs') | Out-Null
try { Start-Transcript -Path (Join-Path $root "logs\deploy-pracfinancials-links-$stamp.log") | Out-Null } catch { }

function New-Token([string]$prefix = 'psk_') {
    $b = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
    return $prefix + ([Convert]::ToBase64String($b)).Replace('+', '-').Replace('/', '_').TrimEnd('=')
}
function Sha256Hex([string]$s) { $h = [Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($s)); return -join ($h | ForEach-Object { $_.ToString('x2') }) }
function Is-Blank($v) { return ([string]::IsNullOrWhiteSpace($v) -or $v -match '<.*>' -or $v -eq 'change-me') }

# ---- env files, edited line by line so comments and order stay ----
$files = [ordered]@{
    PracFinancials = 'PracFinancials\.env.docker'; PracVault = 'PracVault\.env.docker'; PracBridge = 'PracBridge\.env.docker'
    PracBills = 'PracBills\.env.docker'; PracGST = 'PracGST\.env.docker'; PracTax = 'PracTax\.env.docker'; pracROC = 'pracROC\.env'
}
$lines = @{}; $changed = @{}
foreach ($app in $files.Keys) {
    $p = Join-Path $root $files[$app]
    if (-not (Test-Path $p)) { throw "$p is missing. Deploy $app first." }
    $lines[$app] = [Collections.Generic.List[string]]@(Get-Content $p)
}
function Get-Val([string]$app, [string]$name) {
    foreach ($l in $lines[$app]) { if ($l -match "^\s*$name\s*=") { return $l.Substring($l.IndexOf('=') + 1).Trim() } }
    return ''
}
function Set-Val([string]$app, [string]$name, [string]$value) {
    $list = $lines[$app]
    for ($i = 0; $i -lt $list.Count; $i++) {
        if ($list[$i] -match "^\s*$name\s*=") { if ($list[$i] -ne "$name=$value") { $list[$i] = "$name=$value"; $changed[$app] = $true }; return }
    }
    $list.Add("$name=$value"); $changed[$app] = $true
}
function Get-Entries([string]$app) { return @(((Get-Val $app 'SERVICE_KEYS') -split ';') | ForEach-Object { $_.Trim() } | Where-Object { $_ -and $_ -notmatch '<' }) }
function Has-Entry([string]$app, [string]$caller, [string]$hash) {
    foreach ($e in (Get-Entries $app)) { $b = $e -split ':'; if ($b[0] -eq $caller -and (-not $hash -or $b[1] -eq $hash)) { return $true } }
    return $false
}
function Set-Entry([string]$app, [string]$caller, [string]$hash, [string]$scope) {
    $keep = @(Get-Entries $app | Where-Object { ($_ -split ':')[0] -ne $caller })
    Set-Val $app 'SERVICE_KEYS' (($keep + "${caller}:${hash}:${scope}") -join ';')
}

# A link: the caller's env holds the raw key ($KeyVar), the provider's SERVICE_KEYS holds caller:sha256:scope.
# Kept when both sides match; issued again when either side is missing or they disagree.
function Link([string]$callerApp, [string]$callerKey, [string]$keyVar, [string]$provider, [string]$scope) {
    $raw = Get-Val $callerApp $keyVar
    if (-not (Is-Blank $raw) -and (Has-Entry $provider $callerKey (Sha256Hex $raw))) { Write-Host ("  {0,-15} -> {1,-15} {2,-10} already in place" -f $callerApp, $provider, $scope); return }
    $raw = New-Token
    Set-Val $callerApp $keyVar $raw
    Set-Entry $provider $callerKey (Sha256Hex $raw) $scope
    Write-Host ("  {0,-15} -> {1,-15} {2,-10} new key" -f $callerApp, $provider, $scope)
}

Write-Host '== Service keys' -ForegroundColor Cyan
$out = [ordered]@{
    PracVault = @('PRACVAULT', 'documents', 'http://pracvault-api:8000'); PracBridge = @('PRACBRIDGE', 'records', 'http://pracbridge-api:8000')
    PracBills = @('PRACBILLS', 'books', 'http://pracbills-api:8000'); PracGST = @('PRACGST', 'returns', 'http://pracgst-api:8000')
    PracTax = @('PRACTAX', 'ais', 'http://practax-api:8000'); pracROC = @('PRACROC', 'companies', 'http://pracroc-api:8000')
}
foreach ($p in $out.Keys) {
    $v = $out[$p]
    Set-Val 'PracFinancials' "$($v[0])_URL" $v[2]
    Link 'PracFinancials' 'pracfinancials' "$($v[0])_SERVICE_KEY" $p $v[1]
}
foreach ($c in @(@('PracTax', 'practax', 'books'), @('pracROC', 'pracroc', 'statements'))) {
    Set-Val $c[0] 'PRACFINANCIALS_URL' 'http://pracfinancials-api:8000'
    Set-Val $c[0] 'PRACFINANCIALS_WEB_URL' 'https://financials.db2.in'
    Link $c[0] $c[1] 'PRACFINANCIALS_SERVICE_KEY' 'PracFinancials' $c[2]
}
# PracHub calls PracFinancials's party webhook; the raw key lives only in PracHub's database (sent on stdin below).
$prachubKey = ''
if (-not (Has-Entry 'PracFinancials' 'prachub' '')) {
    $prachubKey = New-Token
    Set-Entry 'PracFinancials' 'prachub' (Sha256Hex $prachubKey) 'events'
    Write-Host '  PracHub         -> PracFinancials  events     new key (party webhook)'
} else { Write-Host '  PracHub         -> PracFinancials  events     already in place' }

# ---- PracHub first, then the env files ----
function Invoke-HubPython([string]$py) {
    Push-Location $hubDir
    try { $o = $py | docker compose --env-file .env.docker exec -T api python -; $code = $LASTEXITCODE } finally { Pop-Location }
    $o | ForEach-Object { Write-Host $_ }
    return @{ Out = @($o); Code = $code }
}
Write-Host '== PracHub' -ForegroundColor Cyan
$scopePy = @'
from sqlalchemy import select
from app import audit
from app.database import SessionLocal
from app.models import ServiceClient
WANT = {"engagements:read", "engagements:write", "parties:read"}
with SessionLocal() as db:
    rows = db.scalars(select(ServiceClient).where(ServiceClient.app_key == "pracfinancials", ServiceClient.active.is_(True))).all()
    for sc in rows:
        have = set(sc.scopes or [])
        if WANT - have:
            sc.scopes = sorted(have | WANT)
            audit.record(db, actor=audit.SystemActor("deploy-pracfinancials-links"), action="service_client.update",
                         entity_type="service_client", entity_id=str(sc.id), label="pracfinancials " + ",".join(sc.scopes),
                         emit=False, tenant_id=sc.tenant_id)
    db.commit()
    print(f"  SCOPES {len(rows)} active pracfinancials key(s): " + "; ".join(",".join(sc.scopes) for sc in rows))
'@
if ($DryRun) { Write-Host '  would add engagements:read, engagements:write, parties:read to the pracfinancials key'; if ($prachubKey) { Write-Host '  would point the party webhook at PracFinancials' } }
else {
    $r = Invoke-HubPython $scopePy
    if ($r.Code -ne 0) { throw 'PracHub scope update failed: no env file was written. Is the PracHub stack running?' }
    if (-not ($r.Out -match 'SCOPES [1-9]')) { Write-Host '  PracHub has no active pracfinancials key: run deploy-new-apps.ps1 for PracFinancials, then this again.' -ForegroundColor Yellow }
    if ($prachubKey) {
        $json = ConvertTo-Json -Compress -InputObject @([ordered]@{ app_key = 'pracfinancials'; name = 'PracFinancials'; tenant_id = (Get-Val 'PracFinancials' 'PRACAUTH_TENANT_ID'); scopes = @();
            hub_key = ''; prachub_key = $prachubKey; governance = $false; api_url = 'http://pracfinancials-api:8000' })
        $r = Invoke-HubPython ("import json`nWIRE = json.loads(r'''$json''')`n" + (Get-Content -Raw (Join-Path $hubDir 'backend\tools\wire_apps.py')))
        if ($r.Code -ne 0 -or -not ($r.Out -match '^\s*WIRED ')) { throw 'PracHub webhook wiring failed: no env file was written. Fix and re-run.' }
    }
}
Write-Host '== Env files' -ForegroundColor Cyan
foreach ($app in $files.Keys) {
    if (-not $changed[$app]) { Write-Host "  $app unchanged"; continue }
    $p = Join-Path $root $files[$app]
    if ($DryRun) { Write-Host "  would write $p"; continue }
    New-Item -ItemType Directory -Force $envBackup | Out-Null; Copy-Item $p (Join-Path $envBackup ($files[$app] -replace '[\\.]', '_'))
    $lines[$app] | Set-Content -Encoding ascii $p
    Write-Host "  $app updated"
}

# ---- rebuild: new code in PracFinancials, PracBills, PracGST, PracTax, pracROC; new keys in PracVault and PracBridge ----
if ($NoStart -or $DryRun) { Write-Host 'Not rebuilding (-NoStart / -DryRun).'; try { Stop-Transcript | Out-Null } catch { }; return }
$stacks = @('PracVault', 'PracBridge', 'PracBills', 'PracGST', 'PracTax', 'pracROC', 'PracFinancials')
Write-Host "== master-refresh.ps1 -Only $($stacks -join ',')" -ForegroundColor Cyan
try { Stop-Transcript | Out-Null } catch { }
& (Join-Path $root 'master-refresh.ps1') -NoPull -IncludeStopped -Only $stacks
Write-Host ''
Write-Host 'Still to do by hand: restart the PracDevOps API so it reads the new start dependencies in stacks.py.'
Write-Host 'DEPLOY-PRACFINANCIALS-LINKS FINISHED'
