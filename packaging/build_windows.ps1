param(
    [string]$Version = "1.0.0"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "[1/4] Building frontend..."
Push-Location (Join-Path $Root "frontend")
npm ci
npm run build
Pop-Location

Write-Host "[2/4] Syncing backend + PyInstaller..."
Push-Location (Join-Path $Root "backend")
uv sync --frozen --extra package
Pop-Location

Write-Host "[3/4] Running PyInstaller..."
& (Join-Path $Root "backend\.venv\Scripts\pyinstaller.exe") --noconfirm --clean (Join-Path $Root "packaging\aerolab.spec")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$ReleaseDir = Join-Path $Root "release"
if (-not (Test-Path $ReleaseDir)) { New-Item -ItemType Directory -Path $ReleaseDir | Out-Null }
Copy-Item (Join-Path $Root "LICENSE") (Join-Path $Root "dist\AeroLAB\LICENSE") -Force

$ZipPath = Join-Path $ReleaseDir "AeroLAB-portable-win64-v$Version.zip"
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $Root "dist\AeroLAB\*") -DestinationPath $ZipPath
Write-Host "Portable zip created: $ZipPath"

Write-Host "[4/4] Checking Inno Setup compiler (ISCC)..."
$Iscc = Get-Command iscc -ErrorAction SilentlyContinue
if (-not $Iscc) {
    $DefaultIscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
    if (Test-Path $DefaultIscc) { $Iscc = Get-Command $DefaultIscc }
}
if (-not $Iscc) {
    $LocalIscc = "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe"
    if (Test-Path $LocalIscc) { $Iscc = Get-Command $LocalIscc }
}
if ($Iscc) {
    & $Iscc.Source "/DAppVersion=$Version" (Join-Path $Root "packaging\installer.iss")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    Write-Warning "ISCC.exe (Inno Setup 6) not found. Portable zip was built; install Inno Setup 6 to also emit AeroLAB-Installer-v$Version.exe."
}
