param(
    [Parameter(Mandatory=$true)]
    [string]$BackupPath,

    [Parameter(Mandatory=$true)]
    [string]$ConfirmDatabase,

    [string]$ProjectRoot = 'D:\pracspherev3\pracworkos',

    [switch]$Clean
)

$ErrorActionPreference = 'Stop'

Push-Location (Join-Path $ProjectRoot 'backend')

try {
    $argsList = @(
        'scripts/db_restore.py',
        $BackupPath,
        '--confirm-database',
        $ConfirmDatabase
    )

    if ($Clean) {
        $argsList += '--clean'
    }

    & python @argsList

    if ($LASTEXITCODE -ne 0) {
        throw "Database restore failed."
    }
}
finally {
    Pop-Location
}
