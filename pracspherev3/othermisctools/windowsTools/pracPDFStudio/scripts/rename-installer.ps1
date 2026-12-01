# Copy NSIS installer to PracPDFStudio-Setup.exe for distribution naming.
$ErrorActionPreference = "Stop"
$nsisDir = Join-Path $PSScriptRoot "..\src-tauri\target\release\bundle\nsis"
if (-not (Test-Path $nsisDir)) {
  Write-Error "NSIS bundle folder not found: $nsisDir"
}
$setup = Get-ChildItem $nsisDir -Filter "*-setup.exe" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $setup) {
  Write-Error "No NSIS setup executable found in $nsisDir"
}
$dest = Join-Path $nsisDir "PracPDFStudio-Setup.exe"
Copy-Item $setup.FullName $dest -Force
Write-Host "Installer ready: $dest"
