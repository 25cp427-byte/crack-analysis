# CrackSHM Windows Setup Automation Script
param(
    [switch]$CpuOnly,
    [switch]$WithCuda
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
if ($CpuOnly -and $WithCuda) { throw "Choose either -CpuOnly or -WithCuda." }
function Assert-ExitCode([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed (exit $LASTEXITCODE)." }
}
$OldPath = $env:PYTHONPATH
Push-Location $Root
try {

Write-Host "=== CrackSHM - Structural Inspection System Setup ===" -ForegroundColor Cyan

# 1. Locate Python 3.10-3.12 (prefer 3.11)
$PythonExe = Join-Path $Root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe"
    if (-not (Test-Path $PythonExe)) {
        $PythonExe = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
    }
}
if (-not $PythonExe) { throw "Install 64-bit Python 3.11 before running setup.ps1." }
& $PythonExe -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,12) else 1)"
Assert-ExitCode "Python version check (requires 3.10-3.12)"
Write-Host "Using Python: $(& $PythonExe --version)"

# 2. Check Node.js / npm
$NpmCmd = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $NpmCmd) {
    Write-Error "Node.js / npm.cmd not found. Install Node.js 18+ first."
}
Write-Host "Using Node: $(node --version) | npm: $(npm.cmd --version)"

# 3. Create storage and model directories
$dirs = @(
    "storage\originals", "storage\processed", "storage\masks",
    "storage\skeletons", "storage\reports", "storage\thumbnails",
    "models\segformer", "models\yolov8"
)
foreach ($d in $dirs) { New-Item -ItemType Directory -Force -Path $d | Out-Null }

# 4. Create Python virtual environment & install dependencies
if (-not (Test-Path "backend\.venv\Scripts\python.exe")) {
    Write-Host "Creating Python virtual environment in backend\.venv..."
    & $PythonExe -m venv backend\.venv
    Assert-ExitCode "Python environment setup"
}
$VenvPy = Join-Path $Root "backend\.venv\Scripts\python.exe"
& $VenvPy -m pip install --upgrade pip --timeout 120 --retries 10
Assert-ExitCode "Python environment setup"

$torchInstalled = & $VenvPy -c "import importlib.util; print(importlib.util.find_spec('torch') is not None)"
Assert-ExitCode "Python environment setup"
if ($torchInstalled -ne "True" -or $WithCuda -or $CpuOnly) {
    $hasGpu = Get-Command nvidia-smi -ErrorAction SilentlyContinue
    if ($WithCuda -or ($hasGpu -and -not $CpuOnly)) {
        Write-Host "Installing PyTorch with NVIDIA CUDA support (cu128) [note: ~2.7 GB download; pass -CpuOnly for 110 MB CPU wheel]..." -ForegroundColor Green
        & $VenvPy -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128 --timeout 180 --retries 10
        Assert-ExitCode "Python environment setup"
    } else {
        Write-Host "Installing compact CPU PyTorch (2.9.1+cpu) & TorchVision..." -ForegroundColor Yellow
        & $VenvPy -m pip install torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cpu --timeout 120 --retries 10
        Assert-ExitCode "Python environment setup"
    }
} else {
    Write-Host "PyTorch already installed in backend\.venv - preserving existing installation." -ForegroundColor Gray
}

& $VenvPy -m pip install -r backend\requirements.txt --timeout 120 --retries 10
Assert-ExitCode "Python environment setup"

# 5. Install frontend dependencies
Write-Host "Installing frontend npm packages..."
Push-Location frontend
try {
    npm.cmd install
    Assert-ExitCode "npm install"
} finally { Pop-Location }

# 6. Initialize SQLite database
Write-Host "Initializing SQLite database..."
$env:PYTHONPATH = Join-Path $Root "backend"
& $VenvPy -c "from app.database.session import init_db; init_db(); print('Database initialized.')"
Assert-ExitCode "Database initialization"

# 7. Check model weights
$SegWeights = "models\segformer\20230407-024559-best_model.pth"
if (-not (Test-Path $SegWeights)) {
    Write-Host "Downloading verified Apache-2.0 SegFormer-B0 crack weights..." -ForegroundColor Cyan
    Invoke-WebRequest -Uri "https://github.com/Li-Hubing/CrackQR-ImageAnalysis/raw/main/trained_weights/segformer/20230407-024559-best_model.pth" -OutFile $SegWeights -UseBasicParsing
}
if (Test-Path $SegWeights) {
    Write-Host "[OK] SegFormer-B0 weights present: $SegWeights" -ForegroundColor Green
} else {
    Write-Host "[WARN] SegFormer weights missing. See docs/MODEL_SETUP.md" -ForegroundColor Yellow
}

if (Test-Path "models\yolov8\best.pt") {
    Write-Host "[OK] Custom YOLOv8-Seg weights present: models\yolov8\best.pt" -ForegroundColor Green
} else {
    Write-Host "[INFO] Optional YOLOv8-Seg crack weights not installed (models\yolov8\best.pt). SegFormer-B0 is ready as default." -ForegroundColor Gray
}

Write-Host "`nSetup complete! Start servers with: .\start.ps1" -ForegroundColor Cyan
} finally {
    $env:PYTHONPATH = $OldPath
    Pop-Location
}
