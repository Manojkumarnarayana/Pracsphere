# One-off (2026-11-02): first deployment of PracSIVault (pracSI\PracSIVault). Safe to re-run: an existing
# .env.docker and the database volume are kept.
#   powershell -ExecutionPolicy Bypass -File D:\pracspherev3\deploy-pracsivault.ps1
# First run creates .env.docker with a new DB password, a new VAULT_KEYS master key and service keys for
# pracAgentLite (agent), pracBrowser (redeem + vault + fill), pracAgentChromeEX (redeem) and pracMDOCR (vault).
# The service keys are written to pracSI\PracSIVault\service-keys-ONCE.txt for you to paste into those apps,
# then DELETE that file. Back up VAULT_KEYS off this machine: without it nothing in the vault can be decrypted.
$ErrorActionPreference = 'Stop'
$root = 'D:\pracspherev3'
$app = Join-Path $root 'pracSI\PracSIVault'
$envFile = Join-Path $app '.env.docker'

function New-Secret([int]$n = 32) { $b = New-Object byte[] $n; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); return $b }
function New-FernetKey { return ([Convert]::ToBase64String((New-Secret 32))).Replace('+', '-').Replace('/', '_') }
function New-Token([string]$prefix) { return $prefix + ([Convert]::ToBase64String((New-Secret 32))).Replace('+', '-').Replace('/', '_').TrimEnd('=') }
function Sha256Hex([string]$s) { $h = [Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($s)); return -join ($h | ForEach-Object { $_.ToString('x2') }) }

docker network inspect pracsphere *> $null; if ($LASTEXITCODE -ne 0) { docker network create pracsphere | Out-Null }

if (-not (Test-Path $envFile)) {
    Write-Host '== Creating .env.docker (new secrets)' -ForegroundColor Cyan
    $keys = [ordered]@{
        'pracagentlite'     = @{ Scope = 'agent';        Where = 'pracSI\pracAgentLite profile .env: PRACSIVAULT_AGENT_KEY' }
        'pracbrowser'       = @{ Scope = 'redeem|vault|fill'; Where = 'pracSI\pracBrowser\.env.docker: SIVAULT_SERVICE_KEY (SIVAULT_URL=http://pracsivault-api:8000)' }
        'pracagentchromeex' = @{ Scope = 'redeem';       Where = 'pracSI\pracAgentChromeEX\.env.docker: SIVAULT_SERVICE_KEY (SIVAULT_URL=http://pracsivault-api:8000)' }
        'pracmdocr'         = @{ Scope = 'vault';        Where = 'pracSI\pracMDOCR\.env.docker: PRACAI_SERVICE_KEY with PRACAI_URL=http://pracsivault-api:8000, VAULT_MODE=http' }
    }
    $entries = @(); $once = @("PracSIVault service keys, created $(Get-Date -Format s). Paste each into its app, then DELETE this file.", '')
    foreach ($k in $keys.Keys) {
        $plain = New-Token 'psk_'
        $entries += "${k}:$(Sha256Hex $plain):$($keys[$k].Scope)"
        $once += "$k ($($keys[$k].Scope)) -> $($keys[$k].Where)"; $once += "    $plain"; $once += ''
    }
    $tenant = Read-Host 'PracAuth tenant id (uuid) for PRACAUTH_TENANT_ID (Enter to fill in later)'
    $lines = (Get-Content (Join-Path $app 'docker.env.example')) | Where-Object { $_ -notmatch '^\s*#' -and $_ -match '=' }
    $map = [ordered]@{}; foreach ($l in $lines) { $i = $l.IndexOf('='); $map[$l.Substring(0, $i)] = $l.Substring($i + 1) }
    $map['PRACSIVAULT_DB_PASSWORD'] = ([Convert]::ToBase64String((New-Secret 24))).Replace('+', 'A').Replace('/', 'B').Replace('=', '')
    $map['VAULT_KEYS'] = New-FernetKey
    $map['SERVICE_KEYS'] = ($entries -join ';')
    $map['PRACAUTH_TENANT_ID'] = $tenant
    $map['HUB_SERVICE_KEY'] = ''
    ($map.Keys | ForEach-Object { "$_=$($map[$_])" }) | Set-Content -Encoding ascii $envFile
    $once | Set-Content -Encoding ascii (Join-Path $app 'service-keys-ONCE.txt')
    Write-Host "Created $envFile and service-keys-ONCE.txt." -ForegroundColor Green
    Write-Host 'BACK UP the VAULT_KEYS line from .env.docker to your password manager now.' -ForegroundColor Yellow
}

Write-Host '== PracSIVault: build and start' -ForegroundColor Cyan
Push-Location $app
docker compose --env-file .env.docker up -d --build
Pop-Location
Start-Sleep -Seconds 15
try { $h = Invoke-RestMethod 'http://127.0.0.1:5340/api/health' -TimeoutSec 10; Write-Host "PracSIVault: $($h.status) (db $($h.db))" }
catch { Write-Host "PracSIVault not answering yet on 5340: $($_.Exception.Message)" -ForegroundColor Yellow }

Write-Host ''
Write-Host 'Next steps:' -ForegroundColor Cyan
Write-Host '  1. Restart PracAuth so it accepts the new sign-in return address (sivault.db2.in, 127.0.0.1:5340/5341):'
Write-Host '       cd D:\pracspherev3\PracAuth; docker compose --env-file .env.docker up -d'
Write-Host '  2. Give people access:  cd D:\pracspherev3\PracAuth; python scripts\govern.py grant you@firm.in pracsivault admin'
Write-Host '  3. Cloudflare: route sivault.db2.in to http://127.0.0.1:5340'
Write-Host '  4. PracHub > Admin > Register app: http://pracsivault-api:8000/api/manifest; put the key PracHub issues in HUB_SERVICE_KEY'
Write-Host '  5. Paste the keys from service-keys-ONCE.txt into the apps it names, restart them, then delete the file.'
