# pracMCP: start / stop / restart / status the pracSI app pracMCP (definition: ..\apps.json).
#   .\pracMCP.ps1                       start the local dev servers (api, worker/outbox, web) in their own windows
#   .\pracMCP.ps1 stop | status | restart
#   .\pracMCP.ps1 start -Migrate        run Alembic first (pracMCP also seeds its upstreams)
#   .\pracMCP.ps1 start -With devstack  add an optional process (see apps.json: devstack, model, desktop ...)
#   .\pracMCP.ps1 start -Only api       just these processes
#   .\pracMCP.ps1 start -Mode docker [-Build]   use the Docker stack instead (stop only stops, never removes data)
#   add -DryRun to print every command and change nothing
param(
    [ValidateSet('start', 'stop', 'restart', 'status')][string]$Action = 'start',
    [ValidateSet('dev', 'docker')][string]$Mode = 'dev',
    [string[]]$Only, [string[]]$With,
    [switch]$Migrate, [switch]$Build, [switch]$DryRun
)
. "$PSScriptRoot\_common.ps1"
Invoke-PracApp -App 'pracMCP' -Action $Action -Mode $Mode -Only $Only -With $With -Migrate $Migrate.IsPresent -Build $Build.IsPresent -DryRun $DryRun.IsPresent
