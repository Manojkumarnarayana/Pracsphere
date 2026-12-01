param(
    [Parameter(Mandatory=$true)]
    [string]$BackupPath,

    [string]$ProjectRoot = 'D:\pracspherev3\pracworkos'
)

$ErrorActionPreference = 'Stop'

Push-Location (Join-Path $ProjectRoot 'backend')

try {
    python scripts/db_backup_verify.py $BackupPath

    if ($LASTEXITCODE -ne 0) {
        throw "Backup verification failed."
    }
}
finally {
    Pop-Location
}
