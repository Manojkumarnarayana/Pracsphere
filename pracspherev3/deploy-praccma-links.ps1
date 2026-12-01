# deploy-praccma-links.ps1 (2026-11-16): connect PracCMA to the apps it reads from (contract 28).
#   powershell -ExecutionPolicy Bypass -File D:\pracspherev3\deploy-praccma-links.ps1
#   ... -DryRun (show what it would do)   -NoStart (keys and env only, no rebuild)
#
# Safe to re-run: a key already in place on both sides is kept; only a missing or one-sided key is issued again.
#  1. Issues the service keys PracCMA needs, each with one scope, and writes the raw key in PracCMA's env file and only its
#     sha256 in the provider's SERVICE_KEYS:
#       PracCMA -> PracFinancials (statements)   PracCMA -> pracROC (companies)
#  2. Rebuilds PracFinancials (statements feed now carries ledgers and the comparative column) and PracCMA (migration 0003),
#     and restarts pracROC so it reads the new key, through master-refresh.ps1 (database backup first).
# Prints no keys. Copies of every env file it changes go to D:\pracsphere-backups\_env (outside the repo).
param([switch]$DryRun, [switch]$NoStart)
$ErrorActionPreference = 'Stop'
$root = 'D:\pracspherev3'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$envBackup = Join-Path 'D:\pracsphere-backups\_env' $stamp
New-Item -ItemType Directory -Force (Join-Path $root 'logs') | Out-Null
try { Start-Transcript -Path (Join-Path $root "logs\deploy-praccma-links-$stamp.log") | Out-Null } catch { }

function New-Token([string]$prefix = 'psk_') {
    $b = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
    return $prefix + ([Convert]::ToBase64String($b)).Replace('+', '-').Replace('/', '_').TrimEnd('=')
}
function Sha256Hex([string]$s) { $h = [Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($s)); return -join ($h | ForEach-Object { $_.ToString('x2') }) }
function Is-Blank($v) { return ([string]::IsNullOrWhiteSpace($v) -or $v -match '<.*>' -or $v -eq 'change-me') }

# ---- env files, edited line by line so comments and order stay ----
$files = [ordered]@{ PracCMA = 'PracCMA\.env.docker'; PracFinancials = 'PracFinancials\.env.docker'; pracROC = 'pracROC\.env' }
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
function Link([string]$callerApp, [string]$callerKey, [string]$keyVar, [string]$provider, [string]$scope) {
    $raw = Get-Val $callerApp $keyVar
    if (-not (Is-Blank $raw) -and (Has-Entry $provider $callerKey (Sha256Hex $raw))) { Write-Host ("  {0,-15} -> {1,-15} {2,-10} already in place" -f $callerApp, $provider, $scope); return }
    $raw = New-Token
    Set-Val $callerApp $keyVar $raw
    Set-Entry $provider $callerKey (Sha256Hex $raw) $scope
    Write-Host ("  {0,-15} -> {1,-15} {2,-10} new key" -f $callerApp, $provider, $scope)
}

Write-Host '== Service keys' -ForegroundColor Cyan
Set-Val 'PracCMA' 'PRACFINANCIALS_URL' 'http://pracfinancials-api:8000'
Set-Val 'PracCMA' 'PRACFINANCIALS_WEB_URL' 'https://financials.db2.in'
Link 'PracCMA' 'praccma' 'PRACFINANCIALS_SERVICE_KEY' 'PracFinancials' 'statements'
Set-Val 'PracCMA' 'PRACROC_URL' 'http://pracroc-api:8000'
Link 'PracCMA' 'praccma' 'PRACROC_SERVICE_KEY' 'pracROC' 'companies'

Write-Host '== Env files' -ForegroundColor Cyan
foreach ($app in $files.Keys) {
    if (-not $changed[$app]) { Write-Host "  $app unchanged"; continue }
    $p = Join-Path $root $files[$app]
    if ($DryRun) { Write-Host "  would write $p"; continue }
    New-Item -ItemType Directory -Force $envBackup | Out-Null; Copy-Item $p (Join-Path $envBackup ($files[$app] -replace '[\\.]', '_'))
    $lines[$app] | Set-Content -Encoding ascii $p
    Write-Host "  $app updated"
}

if ($NoStart -or $DryRun) { Write-Host 'Not rebuilding (-NoStart / -DryRun).'; try { Stop-Transcript | Out-Null } catch { }; return }
$stacks = @('pracROC', 'PracFinancials', 'PracCMA')
Write-Host "== master-refresh.ps1 -Only $($stacks -join ',')" -ForegroundColor Cyan
try { Stop-Transcript | Out-Null } catch { }
& (Join-Path $root 'master-refresh.ps1') -NoPull -IncludeStopped -Only $stacks
Write-Host ''
Write-Host 'Still to do by hand: restart the PracDevOps API so it reads the new start dependencies in stacks.py.'
Write-Host 'DEPLOY-PRACCMA-LINKS FINISHED'
