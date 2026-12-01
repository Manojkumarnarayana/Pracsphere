# pracBrowser: the Tauri desktop browser for government portals plus its backend (api 8380, web console 5381).
# Start opens api + web, then the desktop window; stop closes the window gracefully first. Definition: ..\apps.json.
#   .\pracBrowser.ps1                       api + web console in their own windows, then the pracBrowser desktop window
#   .\pracBrowser.ps1 stop | status | restart
#   .\pracBrowser.ps1 start -Migrate        run Alembic first (pracMCP also seeds its upstreams)
#   .\pracBrowser.ps1 start -With devstack  add an optional process (see apps.json: devstack, model, desktop ...)
#   .\pracBrowser.ps1 start -Only api       just these processes
#   .\pracBrowser.ps1 start -Mode docker [-Build]   use the Docker stack instead (stop only stops, never removes data)
#   add -DryRun to print every command and change nothing
param(
    [ValidateSet('start', 'stop', 'restart', 'status')][string]$Action = 'start',
    [ValidateSet('dev', 'docker')][string]$Mode = 'dev',
    [string[]]$Only, [string[]]$With,
    [switch]$Migrate, [switch]$Build, [switch]$DryRun
)
. "$PSScriptRoot\_common.ps1"
Invoke-PracApp -App 'pracBrowser' -Action $Action -Mode $Mode -Only $Only -With $With -Migrate $Migrate.IsPresent -Build $Build.IsPresent -DryRun $DryRun.IsPresent
