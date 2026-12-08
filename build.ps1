<#
.SYNOPSIS
    Builds the SmartSorterPro v4 application and optional Inno Setup installer.
#>
param(
    [switch]$SkipInstaller,
    [switch]$SkipClean,
    [string]$IsccPath = ""
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$V4Root = Join-Path $ProjectRoot "SmartSorterPro_v4"
$SpecFile = Join-Path $V4Root "SmartSorterPro_v4.spec"
$DistDir = Join-Path $ProjectRoot "dist"
$BuildDir = Join-Path $ProjectRoot "build"
$ExePath = Join-Path $DistDir "SmartSorterPro.exe"
$VersionFile = Join-Path $ProjectRoot "VERSION"
if (-not (Test-Path $VersionFile)) { throw "VERSION file not found." }
$AppVersion = (Get-Content -LiteralPath $VersionFile -Raw).Trim()
if ($AppVersion -notmatch "^\d+\.\d+\.\d+$") { throw "Invalid VERSION value: $AppVersion" }

if (-not (Test-Path $SpecFile)) { throw "v4 PyInstaller spec not found: $SpecFile" }
if (-not (Test-Path (Join-Path $V4Root "main.py"))) { throw "v4 entry point not found." }

if (-not $SkipClean) {
    foreach ($folder in @($BuildDir, $DistDir, (Join-Path $ProjectRoot "Output"))) {
        if (Test-Path $folder) { Remove-Item -LiteralPath $folder -Recurse -Force }
    }
}

Write-Host "[1/3] Building SmartSorterPro v4..." -ForegroundColor Cyan
Push-Location $V4Root
try {
    & pyinstaller $SpecFile --noconfirm --clean --distpath $DistDir --workpath $BuildDir
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }
}
finally { Pop-Location }

if (-not (Test-Path $ExePath)) { throw "Expected v4 executable was not created: $ExePath" }
$sizeMB = [math]::Round((Get-Item -LiteralPath $ExePath).Length / 1MB, 2)
Write-Host "Created $ExePath ($sizeMB MB)" -ForegroundColor Green

if ($SkipInstaller) {
    Write-Host "Installer skipped by request." -ForegroundColor Yellow
    exit 0
}

Write-Host "[2/3] Locating Inno Setup..." -ForegroundColor Cyan
if (-not $IsccPath) {
    $command = Get-Command iscc.exe -ErrorAction SilentlyContinue
    if ($command) { $IsccPath = $command.Source }
}
if (-not $IsccPath) {
    $candidates = @(
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
    )
    $IsccPath = $candidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
}
if (-not $IsccPath) {
    Write-Warning "Inno Setup not found. EXE is ready in dist\SmartSorterPro.exe."
    exit 0
}

Write-Host "[3/3] Building installer..." -ForegroundColor Cyan
& $IsccPath (Join-Path $ProjectRoot "installer.iss") "/DMyAppVersion=$AppVersion"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed with exit code $LASTEXITCODE" }
$InstallerPath = Join-Path $ProjectRoot "Output\SmartSorterPro_Setup_v$AppVersion.exe"
if (-not (Test-Path $InstallerPath)) { throw "Expected installer was not created: $InstallerPath" }
$installerSizeMB = [math]::Round((Get-Item -LiteralPath $InstallerPath).Length / 1MB, 2)
Write-Host "Created $InstallerPath ($installerSizeMB MB)" -ForegroundColor Green
Write-Host "Build completed successfully." -ForegroundColor Green
