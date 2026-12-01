# Shared engine for the per-app pracSI scripts. Dot-sourced by <App>.ps1 and all.ps1; do not run it directly.
# App definitions (ports, commands) live in ..\apps.json - edit them there, not here.
# Nothing here installs a service or scheduled task: every process opens in its own window and is stopped by 'stop'
# or by closing the window (repo rule: no autostart, stop local servers when done).
# Desktop apps (type 'app', e.g. the pracBrowser Tauri browser) start without a console and are closed gracefully by
# PID (WM_CLOSE first, so WebView2 can save its state); msedgewebview2.exe is never killed by name.

$script:CfgPath = Join-Path (Split-Path $PSScriptRoot -Parent) 'apps.json'
$script:SiRoot  = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent    # ...\pracspherev3\pracSI
$script:Cfg     = Get-Content $script:CfgPath -Raw | ConvertFrom-Json

function Write-Step([string]$m) { Write-Host $m }
function Write-Warn([string]$m) { Write-Host "  ! $m" -ForegroundColor Yellow }

function Invoke-Cmd([string]$Exe, [string[]]$ArgList, [string]$Cwd, [bool]$DryRun) {
    Write-Step "  > ($Cwd) $Exe $($ArgList -join ' ')"
    if ($DryRun) { return 0 }
    Push-Location $Cwd
    try { & $Exe @ArgList | Out-Host; return [int]$LASTEXITCODE } finally { Pop-Location }
}

function Test-Port([int]$Port) {
    return [bool](Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
}

function Get-Marker([string]$App, [string]$Proc) { return "PracSI:${App}:${Proc}" }

function Get-ProcCommand($Proc, [string]$AppDir) {
    $cwd = if ($Proc.cwd -eq '.') { $AppDir } else { Join-Path $AppDir $Proc.cwd }
    switch ($Proc.type) {
        'py'   { return @{ Cwd = $cwd; Exe = (Join-Path $cwd '.venv\Scripts\python.exe'); Args = $Proc.args } }
        'vite' { return @{ Cwd = $cwd; Exe = 'npx.cmd'; Args = "vite $($Proc.args)" } }
        'npm'  { return @{ Cwd = $cwd; Exe = 'npm.cmd'; Args = $Proc.args } }
        'exe'  { return @{ Cwd = $cwd; Exe = $Proc.path; Args = $Proc.args } }
        'ps'   { return @{ Cwd = $cwd; Exe = $null; Args = $Proc.args } }
        'app'  { return @{ Cwd = $cwd; Exe = (Find-AppExe $Proc $AppDir); Args = $Proc.args } }
    }
}

# ---- desktop (GUI) apps ----
function Get-AppPaths($Proc, [string]$AppDir) {
    foreach ($p in $Proc.paths) {
        $e = [Environment]::ExpandEnvironmentVariables($p)
        if (-not [IO.Path]::IsPathRooted($e)) { $e = Join-Path $AppDir $e }
        $e
    }
}
function Find-AppExe($Proc, [string]$AppDir) {
    foreach ($e in (Get-AppPaths $Proc $AppDir)) { if (Test-Path $e) { return $e } }
    return $null
}
function Get-AppRunning($Proc, [string]$AppDir) {
    $paths = @(Get-AppPaths $Proc $AppDir)
    return @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.ExecutablePath -and ($paths -contains $_.ExecutablePath) })
}
function Invoke-AppProc([string]$Action, $Proc, [string]$AppDir, [bool]$DryRun) {
    $running = Get-AppRunning $Proc $AppDir
    switch ($Action) {
        'status' { Write-Host ("  {0,-10} {1}" -f $Proc.name, $(if ($running.Count) { "UP   (pid $($running.ProcessId -join ','))" } else { 'down' })) }
        'start' {
            if ($running.Count) { Write-Host ("  {0,-10} already running (pid {1})" -f $Proc.name, ($running.ProcessId -join ',')); return }
            $exe = Find-AppExe $Proc $AppDir
            if (-not $exe) {
                if ($DryRun) { $exe = @(Get-AppPaths $Proc $AppDir)[0] }
                else { Write-Warn "$($Proc.name): not built yet. Build it: $($Proc.build)"; return }
            }
            Write-Host ("  {0,-10} start {1}{2}" -f $Proc.name, $exe, $(if ($Proc.note) { "  ($($Proc.note))" } else { '' }))
            if ($DryRun) { return }
            $sp = @{ FilePath = $exe; WorkingDirectory = (Split-Path $exe) }
            if ($Proc.args) { $sp.ArgumentList = $Proc.args }
            Start-Process @sp | Out-Null
        }
        'stop' {
            foreach ($r in $running) {
                Write-Step "  close $($Proc.name) (pid $($r.ProcessId))"
                if ($DryRun) { continue }
                $gp = Get-Process -Id $r.ProcessId -ErrorAction SilentlyContinue
                if (-not $gp) { continue }
                [void]$gp.CloseMainWindow()
                if (-not $gp.WaitForExit(10000)) { Write-Warn "did not close in 10 s; forcing"; & taskkill.exe /PID $r.ProcessId /T /F | Out-Null }
            }
        }
    }
}

function Select-Procs($AppCfg, [string[]]$Only, [string[]]$With) {
    $out = @()
    foreach ($p in $AppCfg.processes) {
        $opt = [bool]$p.optional
        if ($Only -and $Only.Count -gt 0) { if ($Only -contains $p.name) { $out += $p } }
        elseif (-not $opt -or ($With -contains $p.name)) { $out += $p }
    }
    return $out
}

function Stop-ByMarker([string]$Marker, [bool]$DryRun) {
    # kills the console window we opened (whole tree) - found by the marker in its command line
    $hits = @(Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine.Contains($Marker) -and $_.ProcessId -ne $PID })
    foreach ($h in $hits) {
        Write-Step "  stop $Marker (pid $($h.ProcessId))"
        if (-not $DryRun) { & taskkill.exe /PID $h.ProcessId /T /F | Out-Null }
    }
    return $hits.Count
}

function Stop-ByPort([int]$Port, [string]$AppDir, [string]$Match, [bool]$DryRun) {
    # fallback for servers started outside these scripts; kills only a process whose command line is this app's
    $conns = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($c.OwningProcess)" -ErrorAction SilentlyContinue
        $cl = [string]$p.CommandLine
        if ($cl.Contains($AppDir) -or ($Match -and $cl.Contains($Match))) {
            Write-Step "  stop port $Port (pid $($c.OwningProcess))"
            if (-not $DryRun) { & taskkill.exe /PID $c.OwningProcess /T /F | Out-Null }
        }
        else { Write-Warn "port $Port is held by pid $($c.OwningProcess), which does not look like this app's; left alone" }
    }
}

function Invoke-Docker([string]$App, $AppCfg, [string]$Action, [bool]$Build, [bool]$DryRun) {
    $dir = Join-Path $script:SiRoot $AppCfg.dir
    $base = @('compose')
    $d = $AppCfg.docker
    if ($d.file) { $base += @('-f', $d.file) }
    elseif ((Test-Path (Join-Path $dir '.env.docker')) -and $d.envFile -ne $false) { $base += @('--env-file', '.env.docker') }
    switch ($Action) {
        'start' {
            if (-not $DryRun -and -not (& docker network ls --format '{{.Name}}' | Where-Object { $_ -eq $script:Cfg.network })) {
                [void](Invoke-Cmd 'docker' @('network', 'create', $script:Cfg.network) $dir $DryRun)
            }
            $a = $base + @('up', '-d'); if ($Build) { $a += '--build' }
            return (Invoke-Cmd 'docker' $a $dir $DryRun)
        }
        'stop'    { return (Invoke-Cmd 'docker' ($base + @('stop')) $dir $DryRun) }      # stop, never down/-v: data is kept
        'restart' { return (Invoke-Cmd 'docker' ($base + @('restart')) $dir $DryRun) }
        'status'  { return (Invoke-Cmd 'docker' ($base + @('ps')) $dir $DryRun) }
    }
}

function Invoke-PracApp {
    param(
        [Parameter(Mandatory)][string]$App,
        [string]$Action = 'start', [string]$Mode = 'dev',
        [string[]]$Only, [string[]]$With,
        [bool]$Migrate = $false, [bool]$Build = $false, [bool]$DryRun = $false
    )
    $appCfg = $script:Cfg.apps.$App
    if (-not $appCfg) { throw "Unknown app '$App'. See apps.json." }
    $appDir = Join-Path $script:SiRoot $appCfg.dir
    Write-Host ""
    Write-Host "== $App : $Action ($Mode) ==" -ForegroundColor Cyan

    if ($Mode -eq 'docker') {
        # desktop apps marked "docker": true run on the host next to the stack (their backend is the stack's API)
        $desk = @(Select-Procs $appCfg $Only $With | Where-Object { $_.type -eq 'app' -and $_.docker })
        if ($Action -in 'stop', 'restart') { foreach ($p in $desk) { Invoke-AppProc 'stop' $p $appDir $DryRun } }
        $rc = Invoke-Docker $App $appCfg $Action $Build $DryRun
        if ($Action -in 'start', 'restart') {
            if ($rc -ne 0) { Write-Warn "docker compose failed (exit $rc)"; return }
            foreach ($p in $desk) { Invoke-AppProc 'start' $p $appDir $DryRun }
        }
        if ($Action -eq 'status') { foreach ($p in $desk) { Invoke-AppProc 'status' $p $appDir $DryRun } }
        return
    }
    if ($Action -eq 'restart') {
        Invoke-PracApp -App $App -Action 'stop' -Mode $Mode -Only $Only -With $With -DryRun $DryRun
        Start-Sleep -Seconds 2
        $Action = 'start'
    }
    $procs = Select-Procs $appCfg $Only $With

    if ($Action -eq 'status') {
        foreach ($p in $procs) {
            if ($p.type -eq 'app') { Invoke-AppProc 'status' $p $appDir $DryRun; continue }
            if ($p.port) { $state = if (Test-Port $p.port) { "UP   :$($p.port)" } else { "down :$($p.port)" } }
            else {
                $mk = Get-Marker $App $p.name
                $n = @(Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($mk) }).Count
                $state = if ($n -gt 0) { 'UP' } else { 'down' }
            }
            Write-Host ("  {0,-10} {1}" -f $p.name, $state)
        }
        if ($appCfg.health -and ($procs | Where-Object { $_.name -eq 'api' })) {
            try { $r = Invoke-WebRequest $appCfg.health -UseBasicParsing -TimeoutSec 3; Write-Host "  health     $($r.StatusCode) $($appCfg.health)" }
            catch { Write-Host "  health     no answer ($($appCfg.health))" }
        }
        return
    }

    if ($Action -eq 'stop') {
        # desktop apps first, so they close before their backend goes away
        foreach ($p in ($procs | Where-Object { $_.type -eq 'app' })) { Invoke-AppProc 'stop' $p $appDir $DryRun }
        foreach ($p in ($procs | Where-Object { $_.type -ne 'app' })) {
            $n = Stop-ByMarker (Get-Marker $App $p.name) $DryRun
            if ($p.port -and (Test-Port $p.port)) { Stop-ByPort $p.port $appDir $p.match $DryRun }
            elseif (-not $p.port -and $p.match -and $n -eq 0) {
                Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
                    Where-Object { $_.CommandLine -and $_.CommandLine.Contains($appDir) -and $_.CommandLine.Contains($p.match) -and $_.ProcessId -ne $PID } |
                    ForEach-Object { Write-Step "  stop $($p.name) (pid $($_.ProcessId))"; if (-not $DryRun) { & taskkill.exe /PID $_.ProcessId /T /F | Out-Null } }
            }
        }
        return
    }

    # ---- start ----
    if ($Migrate) {
        foreach ($m in $appCfg.migrate) {
            $py = Join-Path (Join-Path $appDir $m.cwd) '.venv\Scripts\python.exe'
            if (-not (Test-Path $py) -and -not $DryRun) { Write-Warn "no venv at $py - cannot migrate"; continue }
            $rc = Invoke-Cmd $py ($m.args -split ' ') (Join-Path $appDir $m.cwd) $DryRun
            if ($rc -ne 0) { Write-Warn "migration step failed (exit $rc); not starting $App"; return }
        }
    }
    # servers first, desktop apps last (they need the backend)
    $ordered = @($procs | Where-Object { $_.type -ne 'app' }) + @($procs | Where-Object { $_.type -eq 'app' })
    foreach ($p in $ordered) {
        if ($p.type -eq 'app') {
            $api = $procs | Where-Object { $_.name -eq 'api' -and $_.port } | Select-Object -First 1
            if ($api -and -not $DryRun) {   # give the backend up to 30 s, so the desktop does not open signed out
                for ($i = 0; $i -lt 30 -and -not (Test-Port $api.port); $i++) { Start-Sleep -Seconds 1 }
                if (-not (Test-Port $api.port)) { Write-Warn "api :$($api.port) is not up yet; opening $($p.name) anyway" }
            }
            Invoke-AppProc 'start' $p $appDir $DryRun; continue
        }
        $c = Get-ProcCommand $p $appDir
        if ($p.port -and (Test-Port $p.port)) { Write-Host ("  {0,-10} already running on :{1}" -f $p.name, $p.port); continue }
        if ($p.type -eq 'py' -and -not (Test-Path $c.Exe) -and -not $DryRun) { Write-Warn "$($p.name): no venv at $($c.Exe) - follow docs\setup.md first"; continue }
        if ($p.type -eq 'exe' -and -not (Test-Path $c.Exe) -and -not $DryRun) { Write-Warn "$($p.name): $($c.Exe) not found - skipped"; continue }
        if (($p.type -eq 'vite' -or $p.type -eq 'npm') -and -not (Test-Path (Join-Path $c.Cwd 'node_modules')) -and -not $DryRun) {
            Write-Step "  $($p.name): node_modules missing, running npm install"
            [void](Invoke-Cmd 'npm.cmd' @('install') $c.Cwd $false)
        }
        if ($p.type -eq 'py' -and $p.cwd -eq 'backend' -and -not (Test-Path (Join-Path $c.Cwd '.env')) -and -not $DryRun) { Write-Warn "$($p.name): backend\.env not found (copy .env.example)" }
        $mk = Get-Marker $App $p.name
        $line = if ($p.type -eq 'ps') { $c.Args } else { "& '$($c.Exe)' $($c.Args)" }
        $inner = "`$Host.UI.RawUI.WindowTitle = '$mk'; Set-Location '$($c.Cwd)'; $line"
        Write-Host ("  {0,-10} start{1}" -f $p.name, $(if ($p.note) { "  ($($p.note))" } else { '' }))
        if ($DryRun) { Write-Step "    powershell -NoExit -Command $inner"; continue }
        Start-Process powershell.exe -ArgumentList @('-NoExit', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', $inner) -WorkingDirectory $c.Cwd | Out-Null
    }
    $web = $procs | Where-Object { $_.name -eq 'web' -and $_.port } | Select-Object -First 1
    if ($web) { Write-Host "  open  http://127.0.0.1:$($web.port)" }
}
