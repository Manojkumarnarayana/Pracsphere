<#
  PracAgent for Chrome - AI agent mode: install the native messaging host (decision D-21).

  1. Creates agent-host\.venv and installs the host (Python stdlib only).
  2. Finds the extension id by itself: looks in every Chrome / Edge / Brave profile for the unpacked extension
     loaded from extension\dist (or dist-dev). -ExtensionId overrides. The dev build's pinned id is always allowed.
  3. Writes %LOCALAPPDATA%\PracAgent\in.db2.pracagent.json and registers it for Chrome, Edge, Brave, Chromium (HKCU).
  4. Registers the MCP server as "pracchrome" with PracAgent Lite (pracSI/pracAgentLite:
     `pracagent mcp add pracchrome --command <host exe>`), and with Claude Desktop / Claude Code CLI / Codex when present.

  cd D:\pracspherev3\pracSI\pracAgentChromeEX\agent-host; .\install.ps1
#>
param([string]$ExtensionId = "", [switch]$SkipAgents)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$extDir = Join-Path (Split-Path -Parent $here) "extension"
$devId = "pkbcpabdondncefckalgcmibaccccehd"   # extension/manifest.dev.json key (D-16)
$name = "in.db2.pracagent"

# ---- 1. venv + host
$venv = Join-Path $here ".venv"
if (-not (Test-Path (Join-Path $venv "Scripts\python.exe"))) {
  Write-Host "Creating $venv ..."
  if (Get-Command py -ErrorAction SilentlyContinue) { py -3 -m venv $venv } else { python -m venv $venv }
}
$py = Join-Path $venv "Scripts\python.exe"
& $py -m pip install --quiet --upgrade pip
& $py -m pip install --quiet -e $here
$hostExe = Join-Path $venv "Scripts\pracagent-host.exe"
$mcpExe = Join-Path $venv "Scripts\pracagent-mcp.exe"
if (-not (Test-Path $hostExe)) { throw "pracagent-host.exe was not created in $venv\Scripts" }

# ---- 2. extension id
function Find-ExtensionIds {
  $targets = @((Join-Path $extDir "dist"), (Join-Path $extDir "dist-dev")) | ForEach-Object { $_.TrimEnd('\').ToLower() }
  $roots = @(
    "$env:LOCALAPPDATA\Google\Chrome\User Data",
    "$env:LOCALAPPDATA\Microsoft\Edge\User Data",
    "$env:LOCALAPPDATA\BraveSoftware\Brave-Browser\User Data",
    "$env:LOCALAPPDATA\Chromium\User Data"
  )
  $found = @()
  foreach ($root in $roots) {
    if (-not (Test-Path $root)) { continue }
    foreach ($prof in Get-ChildItem $root -Directory -ErrorAction SilentlyContinue) {
      foreach ($file in @("Secure Preferences", "Preferences")) {
        $f = Join-Path $prof.FullName $file
        if (-not (Test-Path $f)) { continue }
        try { $prefs = Get-Content $f -Raw -Encoding UTF8 | ConvertFrom-Json } catch { continue }
        $settings = $prefs.extensions.settings
        if (-not $settings) { continue }
        foreach ($p in $settings.PSObject.Properties) {
          $path = $p.Value.path
          if ($path -and $targets -contains $path.TrimEnd('\').ToLower()) {
            $found += [pscustomobject]@{ Id = $p.Name; Where = "$($prof.Name) ($root)" }
          }
        }
      }
    }
  }
  $found | Sort-Object Id -Unique
}

$ids = @($devId)
if ($ExtensionId) {
  $ids += $ExtensionId.Trim()
} else {
  $hits = @(Find-ExtensionIds)
  foreach ($h in $hits) { Write-Host "Found PracAgent for Chrome: $($h.Id) in $($h.Where)"; $ids += $h.Id }
  if ($hits.Count -eq 0) {
    Write-Warning ("Extension not found in any browser profile. Load it first: chrome://extensions -> Developer mode -> " +
      "Load unpacked -> $extDir\dist . Then run this script again (or pass -ExtensionId <id>).")
  }
}
$ids = $ids | Select-Object -Unique

# ---- 3. native host manifest + registry
$data = Join-Path $env:LOCALAPPDATA "PracAgent"
New-Item -ItemType Directory -Force -Path $data | Out-Null
$manifestPath = Join-Path $data "$name.json"
[ordered]@{
  name            = $name
  description     = "PracAgent for Chrome - AI agent mode bridge"
  path            = $hostExe
  type            = "stdio"
  allowed_origins = @($ids | ForEach-Object { "chrome-extension://$_/" })
} | ConvertTo-Json -Depth 3 | Set-Content -Path $manifestPath -Encoding UTF8

foreach ($browser in @("Google\Chrome", "Microsoft\Edge", "BraveSoftware\Brave-Browser", "Chromium")) {
  $key = "HKCU:\Software\$browser\NativeMessagingHosts\$name"
  New-Item -Path $key -Force | Out-Null
  Set-Item -Path $key -Value $manifestPath
}
Write-Host "Native host registered: $manifestPath" -ForegroundColor Green
Write-Host "Allowed extension ids: $($ids -join ', ')"

# ---- 4. MCP registration
if (-not $SkipAgents) {
  $registered = @()
  $server = "pracchrome"

  # PracAgent Lite - the suite's own agent (pracSI\pracAgentLite, command `pracagent`)
  $pracagent = Get-Command pracagent -ErrorAction SilentlyContinue
  if ($pracagent) {
    & pracagent mcp add $server --command $mcpExe
    if ($LASTEXITCODE -eq 0) { $registered += "PracAgent Lite (pracagent mcp add $server)" }
    else { Write-Warning "pracagent mcp add $server failed; see pracSI\pracAgentLite\PRACAGENTLITE.md for the manual config.yaml entry." }
  } else {
    Write-Warning ("PracAgent Lite's 'pracagent' command is not on PATH. Once it is installed run: pracagent mcp add $server --command $mcpExe " +
      "(or add mcp_servers.$server.command = $mcpExe to %LOCALAPPDATA%\pracagentlite\config.yaml).")
  }

  # Claude Desktop
  $cfgDir = Join-Path $env:APPDATA "Claude"
  if (Test-Path $cfgDir) {
    $cfg = Join-Path $cfgDir "claude_desktop_config.json"
    $obj = [pscustomobject]@{}
    if (Test-Path $cfg) {
      Copy-Item $cfg "$cfg.bak-pracagent" -Force
      $raw = Get-Content $cfg -Raw -Encoding UTF8
      if ($raw -and $raw.Trim()) { $obj = $raw | ConvertFrom-Json }
    }
    if (-not $obj.PSObject.Properties["mcpServers"]) { $obj | Add-Member -NotePropertyName mcpServers -NotePropertyValue ([pscustomobject]@{}) }
    $entry = [pscustomobject]@{ command = $mcpExe; args = @() }
    if ($obj.mcpServers.PSObject.Properties[$server]) { $obj.mcpServers.$server = $entry }
    else { $obj.mcpServers | Add-Member -NotePropertyName $server -NotePropertyValue $entry }
    # UTF-8 without BOM (Claude Desktop rejects a BOM)
    [IO.File]::WriteAllText($cfg, ($obj | ConvertTo-Json -Depth 20), (New-Object Text.UTF8Encoding $false))
    $registered += "Claude Desktop ($cfg; quit and reopen Claude Desktop)"
  }

  # Claude Code CLI
  if (Get-Command claude -ErrorAction SilentlyContinue) {
    claude mcp remove --scope user $server 2>$null | Out-Null
    claude mcp add --scope user $server -- $mcpExe | Out-Null
    $registered += "Claude Code CLI (user scope)"
  }

  # Codex
  $codexDir = Join-Path $env:USERPROFILE ".codex"
  if (Test-Path $codexDir) {
    $toml = Join-Path $codexDir "config.toml"
    $text = if (Test-Path $toml) { Get-Content $toml -Raw } else { "" }
    if ($text -notmatch "\[mcp_servers\.$server\]") {
      if (Test-Path $toml) { Copy-Item $toml "$toml.bak-pracagent" -Force }
      $block = "`r`n[mcp_servers.$server]`r`ncommand = '$mcpExe'`r`n"
      [IO.File]::AppendAllText($toml, $block, (New-Object Text.UTF8Encoding $false))
    }
    $registered += "Codex ($toml)"
  }

  if ($registered.Count) {
    Write-Host "MCP server '$server' registered with:" -ForegroundColor Green
    $registered | ForEach-Object { Write-Host "  - $_" }
  } else {
    Write-Warning "No agent registered. Point your agent's MCP config at: $mcpExe"
  }
}

Write-Host ""
Write-Host "Next: reload PracAgent for Chrome in chrome://extensions, open its side panel, switch 'AI agent mode' On."
Write-Host "Check: & `"$(Join-Path $venv 'Scripts\pracagent-status.exe')`""
