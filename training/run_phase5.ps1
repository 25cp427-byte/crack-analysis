param([string]$Dataset="datasets/processed/production", [int]$Epochs=100, [switch]$CPU)
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:PYTHONUTF8='1'
if (!$env:CRACK_WORKERS) { $env:CRACK_WORKERS='4' }
$env:PYTHONPATH="$PWD\datasets\processed\deps"
if (-not $CPU) { $env:PYTHONPATH="$PWD\datasets\processed\cuda;$env:PYTHONPATH" }
$env:TEMP="$PWD\datasets\processed\tmp"
$env:TMP=$env:TEMP
New-Item -ItemType Directory -Force $env:TEMP | Out-Null
$python="backend\.venv\Scripts\python.exe"
function Invoke-TrainingStage {
    & $python -u @args
    if ($LASTEXITCODE -ne 0) { throw "Stage failed with code $LASTEXITCODE. See console output." }
}
if (-not $CPU) { Invoke-TrainingStage -c 'import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name())' }
if (!(Test-Path "$Dataset/audit.json")) {
    if (!(Test-Path "$Dataset/verification.json") -or !(Get-Content -Raw "$Dataset/verification.json" | ConvertFrom-Json).complete) {
        Invoke-TrainingStage training/phase5.py $Dataset training/production1000.json
    }
    Invoke-TrainingStage training/verify_phase5.py $Dataset
}
if (!(Test-Path "$Dataset/baseline.json")) { Invoke-TrainingStage training/phase5_score.py $Dataset }
$out='models/segformer/crackshm_v1'
$extra=@()
if (Test-Path "$out/last_model.pth") { $extra+= '--resume' }
Invoke-TrainingStage training/finetune.py $Dataset $out --epochs $Epochs @extra
