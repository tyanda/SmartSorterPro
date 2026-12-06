<#
.SYNOPSIS
    SmartSorterPro build script.
    Builds .exe via PyInstaller, then creates installer via Inno Setup.
#>

param(
    [switch]$SkipInstaller,
    [switch]$SkipClean,
    [string]$IsccPath = ""  # Путь к iscc.exe, если не найден автоматически
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  SmartSorterPro - Build" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. Clean old folders
if (-not $SkipClean) {
    Write-Host "[1/4] Cleaning build/ and dist/ folders..." -ForegroundColor Yellow

    $foldersToRemove = @("build", "dist", "Output")
    foreach ($folder in $foldersToRemove) {
        $path = Join-Path $ProjectRoot $folder
        if (Test-Path $path) {
            Remove-Item -Path $path -Recurse -Force
            Write-Host "  + Removed: $folder" -ForegroundColor Green
        } else {
            Write-Host "  - Not found: $folder" -ForegroundColor Gray
        }
    }
} else {
    Write-Host "[1/4] Clean skipped (--SkipClean)" -ForegroundColor Gray
}

Write-Host ""

# 2. Build .exe via PyInstaller
Write-Host "[2/4] Building .exe via PyInstaller..." -ForegroundColor Yellow

$specFile = Join-Path $ProjectRoot "SmartSorterPro.spec"
if (-not (Test-Path $specFile)) {
    Write-Host "  ERROR: $specFile not found!" -ForegroundColor Red
    exit 1
}

try {
    pyinstaller $specFile --noconfirm
    Write-Host "  + PyInstaller done" -ForegroundColor Green
} catch {
    Write-Host "  ERROR: PyInstaller failed: $_" -ForegroundColor Red
    exit 1
}

Write-Host ""

# 3. Verify .exe exists
Write-Host "[3/4] Verifying build result..." -ForegroundColor Yellow

$exePath = Join-Path $ProjectRoot "dist" "SmartSorterPro.exe"
if (Test-Path $exePath) {
    $exeSize = (Get-Item $exePath).Length
    $sizeMB = [math]::Round($exeSize / 1MB, 2)
    Write-Host "  + .exe created: $exePath" -ForegroundColor Green
    Write-Host "  + Size: $sizeMB MB" -ForegroundColor Green
} else {
    Write-Host "  ERROR: .exe not found at $exePath" -ForegroundColor Red
    exit 1
}

Write-Host ""

# 4. Build installer via Inno Setup
if (-not $SkipInstaller) {
    Write-Host "[4/4] Building installer via Inno Setup..." -ForegroundColor Yellow

    $issFile = Join-Path $ProjectRoot "installer.iss"
    if (-not (Test-Path $issFile)) {
        Write-Host "  ERROR: $issFile not found!" -ForegroundColor Red
        exit 1
    }

    $isccFound = $false

    # 1. Если путь указан в параметре -IsccPath
    if ($IsccPath -and (Test-Path $IsccPath)) {
        $isccFound = $true
        try {
            & $IsccPath $issFile
            Write-Host "  + Inno Setup done" -ForegroundColor Green
        } catch {
            Write-Host "  ERROR: Inno Setup failed: $_" -ForegroundColor Red
            exit 1
        }
    }

    # 2. Ищем через where (если в PATH)
    if (-not $isccFound) {
        $whereResult = where.exe iscc 2>$null
        if ($whereResult) {
            $isccFound = $true
            try {
                & $whereResult $issFile
                Write-Host "  + Inno Setup done" -ForegroundColor Green
            } catch {
                Write-Host "  ERROR: Inno Setup failed: $_" -ForegroundColor Red
                exit 1
            }
        }
    }

    # 3. Ищем в стандартных путях
    if (-not $isccFound) {
        $isccPaths = @(
            "${env:ProgramFiles}\Inno Setup 6\ISCC.exe",
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
            "${env:ProgramFiles}\Inno Setup 5\ISCC.exe",
            "${env:ProgramFiles(x86)}\Inno Setup 5\ISCC.exe",
            "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe",
            "${env:LOCALAPPDATA}\Programs\Inno Setup 5\ISCC.exe"
        )

        foreach ($path in $isccPaths) {
            if (Test-Path $path) {
                $isccFound = $true
                try {
                    & $path $issFile
                    Write-Host "  + Inno Setup done" -ForegroundColor Green
                } catch {
                    Write-Host "  ERROR: Inno Setup failed: $_" -ForegroundColor Red
                    exit 1
                }
                break
            }
        }
    }

    if (-not $isccFound) {
        Write-Host "  WARNING: Inno Setup not found. Installer not created." -ForegroundColor Yellow
        Write-Host "  Download: https://jrsoftware.org/isdl.php" -ForegroundColor Yellow
        Write-Host "  .exe is in dist/ folder" -ForegroundColor Yellow
    } else {
        $outputDir = Join-Path $ProjectRoot "Output"
        if (Test-Path $outputDir) {
            $setupFiles = Get-ChildItem -Path $outputDir -Filter "*.exe"
            foreach ($file in $setupFiles) {
                $sizeMB = [math]::Round($file.Length / 1MB, 2)
                Write-Host "  + Installer: $($file.Name) ($sizeMB MB)" -ForegroundColor Green
            }
        }
    }
} else {
    Write-Host "[4/4] Installer build skipped (--SkipInstaller)" -ForegroundColor Gray
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Build complete!" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

$exePath = Join-Path $ProjectRoot "dist" "SmartSorterPro.exe"
if (Test-Path $exePath) {
    $exeSize = (Get-Item $exePath).Length
    $sizeMB = [math]::Round($exeSize / 1MB, 2)
    Write-Host ""
    Write-Host "  .exe: dist\SmartSorterPro.exe ($sizeMB MB)" -ForegroundColor White
}

$outputDir = Join-Path $ProjectRoot "Output"
if (Test-Path $outputDir) {
    $setupFiles = Get-ChildItem -Path $outputDir -Filter "*.exe"
    foreach ($file in $setupFiles) {
        $sizeMB = [math]::Round($file.Length / 1MB, 2)
        Write-Host "  Installer: Output\$($file.Name) ($sizeMB MB)" -ForegroundColor White
    }
}
