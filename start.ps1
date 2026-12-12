# Start CrackSHM Backend (FastAPI) and Frontend (Vite) Development Servers
param(
    [switch]$Https
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$VenvPy = Join-Path $Root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    Write-Error "Virtual environment not found. Run .\setup.ps1 first."
}

Write-Host "Starting CrackSHM Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
# Prefer the locally installed CUDA torch + torchvision pair for the API only.
$CudaRoot = Join-Path $Root "datasets/processed/cuda"
$PreviousPythonPath = $env:PYTHONPATH
try {
    if ((Test-Path "$CudaRoot/torch/lib/torch_cuda.dll") -and (Test-Path "$CudaRoot/torchvision/_C.pyd")) {
        $env:PYTHONPATH = (@($CudaRoot, $PreviousPythonPath) | Where-Object { $_ }) -join [IO.Path]::PathSeparator
    }
    $BackendProc = Start-Process -FilePath $VenvPy `
        -ArgumentList "-m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload" `
        -WorkingDirectory (Join-Path $Root "backend") `
        -PassThru
} finally {
    $env:PYTHONPATH = $PreviousPythonPath
}

$Proto = "http"
if ($Https) {
    $env:VITE_HTTPS = "true"
    $Proto = "https"
}

Write-Host "Starting CrackSHM Frontend on ${Proto}://localhost:5173 ..." -ForegroundColor Cyan
Write-Host "Press Ctrl+C to stop both servers." -ForegroundColor Gray

try {
    Push-Location (Join-Path $Root "frontend")
    npm.cmd run dev
} finally {
    Pop-Location
    if ($BackendProc -and -not $BackendProc.HasExited) {
        Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
