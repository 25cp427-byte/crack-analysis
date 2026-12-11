# Generate a local self-signed HTTPS certificate for Vite mobile camera testing over Wi-Fi
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$CertDir = Join-Path $Root "frontend\certs"
New-Item -ItemType Directory -Force -Path $CertDir | Out-Null

$OpenSsl = Get-Command openssl -ErrorAction SilentlyContinue
if ($OpenSsl) {
    & openssl req -x509 -newkey rsa:2048 -nodes -days 365 `
        -keyout (Join-Path $CertDir "dev-key.pem") `
        -out (Join-Path $CertDir "dev-cert.pem") `
        -subj "/CN=CrackSHM-Local-Dev"
    Write-Host "Generated HTTPS dev certificates in frontend\certs\. Run: .\start.ps1 -Https" -ForegroundColor Green
} else {
    Write-Host "OpenSSL CLI not found on PATH. Install OpenSSL or Git for Windows and re-run this script to generate frontend\certs\dev-cert.pem and dev-key.pem." -ForegroundColor Yellow
}
