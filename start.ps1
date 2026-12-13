# Start CrackSHM Backend (FastAPI) and Frontend (Vite) Development Servers
#   .\start.ps1            allow phones on the same network to open the Vite Network URL
#   .\start.ps1 -LocalOnly  limit both servers to this computer
#   .\start.ps1 -Lan       also expose the backend directly on the network
#   .\start.ps1 -Reload    auto-reload backend on code changes (developers only)
#   .\start.ps1 -Https     serve the frontend over HTTPS (needs frontend\certs)
param(
    [switch]$Https,
    [switch]$Lan,
    [switch]$LocalOnly,
    [switch]$Reload
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path


$BackendDir = Join-Path $Root "backend"
$FrontendDir = Join-Path $Root "frontend"
$VenvPy = Join-Path $BackendDir ".venv\Scripts\python.exe"
$OutLog = Join-Path $Root "backend.out.log"
$ErrLog = Join-Path $Root "backend.err.log"
$HealthUrl = "http://127.0.0.1:8000/api/health"

if (-not (Test-Path $VenvPy)) {
    Write-Error "Virtual environment not found. Run .\setup.ps1 first."
}

function Test-Api {
    try {
        $r = Invoke-RestMethod $HealthUrl -TimeoutSec 3
        return ($r.status -eq "ok" -and $r.app -like "CrackSHM*")
    } catch {
        return $false
    }
}

function Stop-Tree($proc) {
    if ($proc -and -not $proc.HasExited) {
        & taskkill.exe /PID $proc.Id /T /F 2>&1 | Out-Null
    }
}

$BackendProc = $null
$Proto = "http"
if ($Https) {
    foreach ($name in "dev-cert.pem", "dev-key.pem") {
        if (-not (Test-Path "$FrontendDir\certs\$name" -PathType Leaf)) {
            throw "Missing frontend certificate file $name. See HOWTORUN.md."
        }
    }
    $Proto = "https"
}
if ($Lan -and $LocalOnly) { throw "Choose either -Lan or -LocalOnly." }
$FrontendHost = if ($LocalOnly) { "127.0.0.1" } else { "0.0.0.0" }
$BackendHost = if ($Lan) { "0.0.0.0" } else { "127.0.0.1" }
$oldHttps = $env:VITE_HTTPS
Push-Location $FrontendDir
try {
    if (-not (Test-Path "node_modules")) {
        npm.cmd install
        if ($LASTEXITCODE -ne 0) { throw "npm install failed ($LASTEXITCODE)." }
    }


    # --- 1. Backend -----------------------------------------------------------
    $listening = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
    if ($listening) {
        if (Test-Api) {
            Write-Host "Backend already running on port 8000 - reusing it." -ForegroundColor Green
        } else {
            Write-Error "Port 8000 is in use by another program that is not the CrackSHM API. Stop it (Get-NetTCPConnection -LocalPort 8000) and try again."
        }
    } else {

        $UvArgs = "-m uvicorn app.main:app --host $BackendHost --port 8000"
        if ($Reload) { $UvArgs += " --reload" }

        Write-Host "Starting CrackSHM Backend on http://${BackendHost}:8000 ..." -ForegroundColor Cyan

        # Same environment as running uvicorn by hand from the backend folder.
        # Optional CUDA torch overlay is kept when present (training laptop only).
        $CudaRoot = Join-Path $Root "datasets\processed\cuda"
        $PreviousPythonPath = $env:PYTHONPATH
        $paths = @()
        if ((Test-Path "$CudaRoot\torch\lib\torch_cuda.dll") -and (Test-Path "$CudaRoot\torchvision\_C.pyd")) {
            $paths += $CudaRoot
        }
        $paths += $BackendDir
        if ($PreviousPythonPath) { $paths += $PreviousPythonPath }

        try {
            $env:PYTHONPATH = ($paths -join [IO.Path]::PathSeparator)
            $BackendProc = Start-Process -FilePath $VenvPy `
                -ArgumentList $UvArgs `
                -WorkingDirectory $BackendDir `
                -WindowStyle Hidden `
                -RedirectStandardOutput $OutLog `
                -RedirectStandardError $ErrLog `
                -PassThru
        } finally {
            $env:PYTHONPATH = $PreviousPythonPath
        }

        # Wait until the API really answers (first start can take a while: torch import)
        $ready = $false
        $deadline = (Get-Date).AddSeconds(120)
        Write-Host "Waiting for backend to become ready" -NoNewline
        while ((Get-Date) -lt $deadline) {
            if ($BackendProc.HasExited) { break }
            if (Test-Api) { $ready = $true; break }
            Write-Host "." -NoNewline
            Start-Sleep -Seconds 2
        }
        Write-Host ""

        if (-not $ready) {
            Write-Host "Backend failed to start. Last log lines:" -ForegroundColor Red
            foreach ($f in @($ErrLog, $OutLog)) {
                if (Test-Path $f) {
                    Write-Host "--- $f ---" -ForegroundColor Yellow
                    Get-Content $f -Tail 30
                }
            }
            Write-Error "Backend did not become healthy. See the log lines above (full logs: $ErrLog)."
        }
        Write-Host "Backend is up." -ForegroundColor Green
    }

    # Show which models the API can see
    try {
        $status = Invoke-RestMethod "http://127.0.0.1:8000/api/models/status" -TimeoutSec 20
        foreach ($m in $status.models.PSObject.Properties.Value) {
            $state = "unavailable"
            if ($m.available) { $state = "available" }
            Write-Host ("  - {0}: {1}" -f $m.display_name, $state) -ForegroundColor Gray
        }
    } catch {
        Write-Host "Could not read /api/models/status: $($_.Exception.Message)" -ForegroundColor Yellow
    }

    # --- 2. Frontend ----------------------------------------------------------
    Write-Host "Starting CrackSHM Frontend on ${Proto}://127.0.0.1:5173 ..." -ForegroundColor Cyan
    if (-not $LocalOnly) {
        Write-Host "On your phone, open the Network URL Vite prints below. Use the same Wi-Fi network." -ForegroundColor Cyan
    }
    Write-Host "Press Ctrl+C to stop both servers." -ForegroundColor Gray

    $env:VITE_HTTPS = if ($Https) { "true" } else { "false" }
    npm.cmd run dev -- --host $FrontendHost --port 5173 --strictPort
    if ($LASTEXITCODE -ne 0) { throw "Frontend stopped ($LASTEXITCODE)." }
} finally {
    $env:VITE_HTTPS = $oldHttps
    Pop-Location
    Stop-Tree $BackendProc
}
