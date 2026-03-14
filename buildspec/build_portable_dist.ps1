$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$launcherDist = Join-Path $repoRoot "dist_slim"
$launcherBuild = Join-Path $repoRoot "build_slim"
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$finalDistRoot = Join-Path $repoRoot ("dist_portable_build_" + $timestamp)
$finalDir = Join-Path $finalDistRoot "FaceProcessorControlCenter"
$runtimeDir = Join-Path $finalDir "python_runtime"
$runtimeSitePackages = Join-Path $runtimeDir "Lib\site-packages"
$appSourceDir = Join-Path $finalDir "app_source"
$buildPythonExe = Join-Path $repoRoot "tools\python_runtime\python.exe"
if (-not (Test-Path $buildPythonExe)) {
    $buildPythonExe = "python"
}
$pythonBase = & $buildPythonExe -c "import sys; print(sys.base_prefix)"
$hostUserSite = & $buildPythonExe -c "import site; print(site.getusersitepackages())"

function Invoke-Step {
    param([string]$Message, [scriptblock]$Action)
    Write-Host "==> $Message"
    & $Action
}

function Copy-Tree {
    param(
        [string]$Source,
        [string]$Destination
    )
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
    $null = robocopy $Source $Destination /E /NFL /NDL /NJH /NJS /NP
    if ($LASTEXITCODE -ge 8) {
        throw "robocopy failed for $Source -> $Destination with exit code $LASTEXITCODE"
    }
}

function Copy-TreeExcludeSitePackages {
    param(
        [string]$Source,
        [string]$Destination
    )
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
    $null = robocopy $Source $Destination /E /NFL /NDL /NJH /NJS /NP /XD (Join-Path $Source "Lib\site-packages")
    if ($LASTEXITCODE -ge 8) {
        throw "robocopy failed for $Source -> $Destination with exit code $LASTEXITCODE"
    }
}

function Remove-IfExists {
    param([string]$PathValue)
    if (Test-Path $PathValue) {
        Remove-Item -Recurse -Force $PathValue
    }
}

Invoke-Step "Running tests before packaging" {
    & $buildPythonExe -m unittest discover -s tests -p "test_*.py" -v
}

Invoke-Step "Building lean launcher with PyInstaller" {
    Remove-IfExists $launcherDist
    Remove-IfExists $launcherBuild
    & pyinstaller --noconfirm --distpath $launcherDist --workpath $launcherBuild FaceProcessorControlCenter.spec
}

Invoke-Step "Creating fresh portable distribution folder" {
    New-Item -ItemType Directory -Force -Path $finalDir | Out-Null
}

Invoke-Step "Copying launcher files" {
    Copy-Tree (Join-Path $launcherDist "FaceProcessorControlCenter") $finalDir
}

Invoke-Step "Copying portable Python base runtime" {
    Copy-TreeExcludeSitePackages $pythonBase $runtimeDir
    New-Item -ItemType Directory -Force -Path $runtimeSitePackages | Out-Null
}

Invoke-Step "Installing backend dependencies into portable runtime" {
    $env:PIP_USER = "0"
    try {
        & $buildPythonExe -m pip install --upgrade --target $runtimeSitePackages -r (Join-Path $repoRoot "requirements.txt") --no-warn-script-location
    } finally {
        Remove-Item Env:PIP_USER -ErrorAction SilentlyContinue
    }
}

Invoke-Step "Copying known-good InsightFace package from host site-packages" {
    $candidateRoots = @(
        $hostUserSite,
        (Join-Path $env:LOCALAPPDATA "Packages\PythonSoftwareFoundation.Python.3.11_qbz5n2kfra8p0\LocalCache\local-packages\Python311\site-packages")
    )
    $insightfaceSrc = $null
    foreach ($root in $candidateRoots) {
        if (-not $root) { continue }
        $candidate = Join-Path $root "insightface"
        if (Test-Path (Join-Path $candidate "app")) {
            $insightfaceSrc = $candidate
            break
        }
    }
    if ($insightfaceSrc) {
        $distInfoSrc = Join-Path (Split-Path $insightfaceSrc -Parent) "insightface-0.7.3.dist-info"
        Remove-IfExists (Join-Path $runtimeSitePackages "insightface")
        Remove-IfExists (Join-Path $runtimeSitePackages "insightface-0.7.3.dist-info")
        Copy-Tree $insightfaceSrc (Join-Path $runtimeSitePackages "insightface")
        if (Test-Path $distInfoSrc) {
            Copy-Tree $distInfoSrc (Join-Path $runtimeSitePackages "insightface-0.7.3.dist-info")
        }
    } else {
        Write-Host "Skipping InsightFace host copy: no candidate contains insightface\\app"
    }
}

Invoke-Step "Copying backend source and runtime files" {
    New-Item -ItemType Directory -Force -Path $appSourceDir | Out-Null
    Copy-Tree (Join-Path $repoRoot "source_code\api") (Join-Path $appSourceDir "api")
    Copy-Tree (Join-Path $repoRoot "source_code\core_engine") (Join-Path $appSourceDir "core_engine")
    Copy-Item (Join-Path $repoRoot "source_code\desktop_launcher.py") (Join-Path $appSourceDir "desktop_launcher.py") -Force
    Copy-Item (Join-Path $repoRoot "source_code\classroom_monitor.py") (Join-Path $appSourceDir "classroom_monitor.py") -Force
    Copy-Item (Join-Path $repoRoot ".env") (Join-Path $finalDir ".env") -Force
    Copy-Item (Join-Path $repoRoot ".env.example") (Join-Path $finalDir ".env.example") -Force
    Copy-Item (Join-Path $repoRoot "README.md") (Join-Path $finalDir "README.md") -Force
    Copy-Item (Join-Path $repoRoot "QUICK_START.md") (Join-Path $finalDir "QUICK_START.md") -Force
    Copy-Item (Join-Path $repoRoot "requirements.txt") (Join-Path $finalDir "requirements.txt") -Force
    if (Test-Path (Join-Path $repoRoot "attendance.db")) {
        Copy-Item (Join-Path $repoRoot "attendance.db") (Join-Path $finalDir "attendance.db") -Force
    }
    if (Test-Path (Join-Path $repoRoot "users_db.pkl")) {
        Copy-Item (Join-Path $repoRoot "users_db.pkl") (Join-Path $finalDir "users_db.pkl") -Force
    }
}

Invoke-Step "Bundling local face models for offline startup" {
    $modelCache = Join-Path $env:USERPROFILE ".insightface\models"
    if (-not (Test-Path $modelCache)) {
        throw "InsightFace model cache was not found at $modelCache"
    }
    Copy-Tree $modelCache (Join-Path $finalDir "models")
}

Invoke-Step "Copying release APK and report if available" {
    $apkPath = Join-Path $repoRoot "attendance_app_flutter\build\app\outputs\flutter-apk\app-release.apk"
    if (Test-Path $apkPath) {
        Copy-Item $apkPath (Join-Path $finalDir "FaceProcessorMobile-release.apk") -Force
    }
    $reportPath = Join-Path $repoRoot "dist\FaceProcessorControlCenter\FaceProcessor_Distribution_Report.docx"
    if (Test-Path $reportPath) {
        Copy-Item $reportPath (Join-Path $finalDir "FaceProcessor_Distribution_Report.docx") -Force
    }
}

Invoke-Step "Writing portable quick notes" {
    @"
Face Processor portable distribution

Run:
  FaceProcessorControlCenter.exe

Do not copy only the EXE. Copy this entire folder.

This package contains:
  - launcher EXE
  - bundled backend source in app_source
  - bundled Python runtime in python_runtime
  - local InsightFace models in models
  - Android release APK

Default backend URL:
  http://127.0.0.1:8000

For Tailscale clients, enter:
  http://<tailscale-ip>:8000
"@ | Set-Content -Encoding UTF8 (Join-Path $finalDir "PORTABLE_README.txt")
}

Invoke-Step "Smoke-testing bundled runtime imports" {
    & (Join-Path $runtimeDir "python.exe") -c "import cv2, numpy, onnxruntime, insightface, PIL, fastapi, uvicorn, requests; print('imports-ok')"
}

Invoke-Step "Smoke-testing backend startup from copied-folder layout" {
    $env:FACE_PROCESSOR_BASE_DIR = $finalDir
    $healthUrl = "http://127.0.0.1:8000/health/"
    $launcherScript = Join-Path $appSourceDir "desktop_launcher.py"
    $proc = Start-Process -FilePath (Join-Path $runtimeDir "python.exe") -ArgumentList @("""$launcherScript""", "--backend") -WorkingDirectory $finalDir -PassThru
    try {
        $healthy = $false
        for ($i = 0; $i -lt 150; $i++) {
            Start-Sleep -Seconds 2
            try {
                $response = Invoke-WebRequest -Method Post -Uri $healthUrl -TimeoutSec 5
                if ($response.StatusCode -eq 200) {
                    $healthy = $true
                    break
                }
            } catch {
            }
        }
        if (-not $healthy) {
            throw "Portable backend did not become healthy at $healthUrl"
        }
    } finally {
        if ($proc -and -not $proc.HasExited) {
            Stop-Process -Id $proc.Id -Force
        }
        Remove-Item Env:FACE_PROCESSOR_BASE_DIR -ErrorAction SilentlyContinue
    }
}

Invoke-Step "Computing final portable size" {
    $bytes = (Get-ChildItem $finalDir -Recurse -File | Measure-Object Length -Sum).Sum
    $sizeGb = [Math]::Round($bytes / 1GB, 2)
    $sizeMb = [Math]::Round($bytes / 1MB, 2)
    Write-Host "Portable package size: $sizeMb MB ($sizeGb GB)"
}

Write-Host "Portable distribution ready at $finalDir"
